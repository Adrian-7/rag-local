"""Salvarea si cautarea in baza de date.

Tot SQL-ul pentru documente si fragmente sta aici, ca restul codului sa nu stie de tabele.
"""
import re
import unicodedata
from dataclasses import dataclass

import numpy as np

from app.db import get_connection
from app.ollama_client import embed, embed_query


@dataclass
class SearchResult:
    document_id: int
    source: str
    chunk_index: int
    content: str
    similarity: float  # 1 = identic ca sens, 0 = fara legatura
    keyword_match: bool = False  # True daca fragmentul contine cuvinte din intrebare
    score: float = 0.0           # scorul combinat (RRF) dupa care se ordoneaza rezultatele


def add_document(source: str, source_type: str, chunks: list[str], title: str | None = None) -> int:
    """Salveaza un document si toate fragmentele lui (cu vectori). Intoarce id-ul documentului."""
    vectors = embed(chunks)  # un singur apel la Ollama pentru toate fragmentele

    with get_connection() as conn:
        # Totul intr-o tranzactie: daca ceva crapa la mijloc, nu ramane un document pe jumatate.
        doc_id = conn.execute(
            "INSERT INTO documents (source, source_type, title) VALUES (%s, %s, %s) RETURNING id",
            (source, source_type, title),
        ).fetchone()[0]

        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (document_id, chunk_index, content, embedding) "
                "VALUES (%s, %s, %s, %s)",
                [(doc_id, i, text, np.array(vec)) for i, (text, vec) in enumerate(zip(chunks, vectors))],
            )
    return doc_id


def search_vector(question: str, k: int = 5) -> list[SearchResult]:
    """Doar cautare dupa sens (vectori). Pastrata pentru comparatie."""
    q = np.array(embed_query(question))

    with get_connection() as conn:
        # "<=>" = distanta cosinus din pgvector (0 = acelasi sens). Similaritatea = 1 - distanta.
        # ORDER BY ... LIMIT k foloseste indexul HNSW ca sa nu compare cu fiecare rand.
        rows = conn.execute(
            """
            SELECT c.document_id, d.source, c.chunk_index, c.content,
                   1 - (c.embedding <=> %s) AS similarity
            FROM chunks c
            JOIN documents d ON d.id = c.document_id
            ORDER BY c.embedding <=> %s
            LIMIT %s
            """,
            (q, q, k),
        ).fetchall()
    return [SearchResult(*row) for row in rows]


# Cuvinte foarte dese care nu ajuta la cautare (scrise fara diacritice).
STOPWORDS = set("""
a ai al ale am ar are as au avea ca cand care cat cata cate cati ce cel cea cei cele cine cu cum
da dar de deci despre din dintre dupa ea ei el ele era este eu fi fie fost iar ii il in inainte
intre isi la lor lui mai ma mi ne nici noi nu o ori pe pentru prin sa sau se si spre sub sunt
te tu un una unde unei unui va voi
the of and or is are was what who when where how on to for
""".split())

CANDIDATES = 20  # cate rezultate aduce fiecare metoda inainte de combinare
RRF_K = 60       # constanta standard din formula Reciprocal Rank Fusion


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def keyword_query(question: str) -> str:
    """Transforma intrebarea intr-o interogare full-text: cuvintele importante legate cu SAU.

    "Ce inseamna codul ROSCI0065 din Delta?" -> "inseamna | codul | rosci0065 | delta"
    """
    words = re.findall(r"\w+", question.lower())
    terms = [w for w in words if len(w) >= 2 and _strip_accents(w) not in STOPWORDS]
    return " | ".join(dict.fromkeys(terms))  # dict.fromkeys = scoate dublurile, pastreaza ordinea


def search(question: str, k: int = 5) -> list[SearchResult]:
    """Cautare HIBRIDA: dupa sens (vectori) + dupa cuvinte exacte (full-text).

    Cele doua liste se combina cu Reciprocal Rank Fusion (RRF):
        scor = 1/(60 + locul in lista vectori) + 1/(60 + locul in lista cuvinte)
    Un fragment bun in ambele liste urca sus; unul gasit doar de o metoda poate intra si el.
    Folosim locul (rank), nu scorurile brute, pentru ca cele doua scoruri au scari diferite.
    """
    q = np.array(embed_query(question))
    tsq = keyword_query(question)

    with get_connection() as conn:
        rows = conn.execute(
            """
            WITH vec AS (           -- top N dupa sens
                SELECT id, row_number() OVER (ORDER BY dist) AS rank
                FROM (SELECT id, embedding <=> %(q)s AS dist
                      FROM chunks ORDER BY dist LIMIT %(n)s) v
            ),
            kw AS (                 -- top N dupa cuvinte
                SELECT id, row_number() OVER (ORDER BY score DESC) AS rank
                FROM (SELECT id, ts_rank_cd(content_tsv, query) AS score
                      FROM chunks, to_tsquery('simple', f_unaccent(%(tsq)s)) query
                      WHERE %(tsq)s <> '' AND content_tsv @@ query
                      ORDER BY score DESC LIMIT %(n)s) k
            ),
            fused AS (              -- RRF: unim cele doua liste
                SELECT coalesce(vec.id, kw.id) AS id,
                       coalesce(1.0 / (%(rrf)s + vec.rank), 0)
                     + coalesce(1.0 / (%(rrf)s + kw.rank), 0) AS score,
                       kw.id IS NOT NULL AS keyword_match
                FROM vec FULL OUTER JOIN kw ON vec.id = kw.id
            )
            SELECT c.document_id, d.source, c.chunk_index, c.content,
                   1 - (c.embedding <=> %(q)s) AS similarity, f.keyword_match, f.score
            FROM fused f
            JOIN chunks c ON c.id = f.id
            JOIN documents d ON d.id = c.document_id
            ORDER BY f.score DESC
            LIMIT %(k)s
            """,
            {"q": q, "tsq": tsq, "n": CANDIDATES, "rrf": RRF_K, "k": k},
        ).fetchall()
    return [SearchResult(*row) for row in rows]


def delete_by_source(source: str) -> int:
    """Sterge toate documentele cu aceasta sursa. Intoarce cate au fost sterse."""
    with get_connection() as conn:
        return conn.execute("DELETE FROM documents WHERE source = %s", (source,)).rowcount


def list_documents() -> list[tuple]:
    """(id, source, source_type, title, numar_fragmente, created_at) pentru fiecare document."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT d.id, d.source, d.source_type, d.title, count(c.id), d.created_at
            FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
            GROUP BY d.id ORDER BY d.id
            """
        ).fetchall()


def delete_document(doc_id: int) -> None:
    """Sterge un document; fragmentele lui dispar automat (ON DELETE CASCADE)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM documents WHERE id = %s", (doc_id,))


if __name__ == "__main__":
    # Demo: salvam un document mic, cautam in el, apoi il stergem.
    fragmente = [
        "Bucurestiul este capitala Romaniei si cel mai mare oras al tarii.",
        "Dunarea se varsa in Marea Neagra printr-o delta.",
        "Muntii Carpati traverseaza Romania sub forma unui arc.",
        "Python a fost creat de Guido van Rossum si lansat in 1991.",
    ]
    doc_id = add_document("demo.txt", "txt", fragmente, title="Demo")
    print(f"Document salvat cu id={doc_id}\n")

    for intrebare in ["Unde se varsa Dunarea?", "Cine a inventat Python?"]:
        print(f"Intrebare: {intrebare}")
        for r in search(intrebare, k=2):
            print(f"  {r.similarity:.3f}  [{r.source} #{r.chunk_index}] {r.content}")
        print()

    delete_document(doc_id)
    print("Document demo sters.")
