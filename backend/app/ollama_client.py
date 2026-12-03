"""Comunicarea cu Ollama prin API-ul lui HTTP (http://localhost:11434).

Ollama ruleaza pe calculator ca un mic server web. Ii trimitem JSON, ne raspunde cu JSON.
"""
import requests

from app.config import EMBED_DIM, EMBED_MODEL, OLLAMA_URL

# qwen3-embedding da rezultate mai bune daca intrebarea are in fata o instructiune.
# Fragmentele de document se trimit fara instructiune.
QUERY_INSTRUCTION = (
    "Instruct: Given a question, retrieve relevant passages that answer the question\n"
    "Query: "
)


def embed(texts: list[str]) -> list[list[float]]:
    """Transforma o lista de texte intr-o lista de vectori (cate unul pentru fiecare text)."""
    response = requests.post(
        f"{OLLAMA_URL}/api/embed",
        json={"model": EMBED_MODEL, "input": texts},
        timeout=300,
    )
    response.raise_for_status()  # arunca eroare daca Ollama a raspuns cu 4xx/5xx
    vectors = response.json()["embeddings"]

    if vectors and len(vectors[0]) != EMBED_DIM:
        raise ValueError(f"Modelul a dat {len(vectors[0])} dimensiuni, asteptam {EMBED_DIM}")
    return vectors


def embed_query(question: str) -> list[float]:
    """Vectorul pentru o intrebare (cu instructiunea in fata)."""
    return embed([QUERY_INSTRUCTION + question])[0]


if __name__ == "__main__":
    # Demo: care propozitie e cea mai apropiata de intrebare?
    import math

    def cosine(a: list[float], b: list[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))

    propozitii = [
        "Pisica doarme pe canapea toata ziua.",
        "Bucurestiul este capitala Romaniei.",
        "Python este un limbaj de programare popular.",
    ]
    intrebare = "Care este capitala Romaniei?"

    vectori = embed(propozitii)
    v_intrebare = embed_query(intrebare)

    print(f"Intrebare: {intrebare}\n")
    for text, v in sorted(zip(propozitii, vectori), key=lambda p: -cosine(v_intrebare, p[1])):
        print(f"  {cosine(v_intrebare, v):.3f}  {text}")
