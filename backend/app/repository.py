"""Salvarea si cautarea in baza de date.

Tot SQL-ul pentru documente si fragmente sta aici, ca restul codului sa nu stie de tabele.
"""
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


def search(question: str, k: int = 5) -> list[SearchResult]:
    """Gaseste cele mai apropiate k fragmente de intrebare."""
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
