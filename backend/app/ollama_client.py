"""Comunicarea cu Ollama prin API-ul lui HTTP (http://localhost:11434).

Ollama ruleaza pe calculator ca un mic server web. Ii trimitem JSON, ne raspunde cu JSON.
"""
import json
from collections.abc import Iterator

import requests

from app.config import EMBED_DIM, EMBED_MODEL, LLM_MODEL, OLLAMA_URL

# qwen3-embedding da rezultate mai bune daca intrebarea are in fata o instructiune.
# Fragmentele de document se trimit fara instructiune.
QUERY_INSTRUCTION = (
    "Instruct: Given a question, retrieve relevant passages that answer the question\n"
    "Query: "
)


EMBED_BATCH_SIZE = 16  # cate texte trimitem intr-o singura cerere


def embed(texts: list[str]) -> list[list[float]]:
    """Transforma o lista de texte intr-o lista de vectori (cate unul pentru fiecare text).

    Trimitem in loturi de cate EMBED_BATCH_SIZE: un document mare poate avea sute de
    fragmente, iar o singura cerere uriasa ar putea depasi timpul de asteptare.
    """
    vectors: list[list[float]] = []
    for start in range(0, len(texts), EMBED_BATCH_SIZE):
        batch = texts[start:start + EMBED_BATCH_SIZE]
        response = requests.post(
            f"{OLLAMA_URL}/api/embed",
            json={"model": EMBED_MODEL, "input": batch},
            timeout=300,
        )
        response.raise_for_status()  # arunca eroare daca Ollama a raspuns cu 4xx/5xx
        vectors.extend(response.json()["embeddings"])

    if vectors and len(vectors[0]) != EMBED_DIM:
        raise ValueError(f"Modelul a dat {len(vectors[0])} dimensiuni, asteptam {EMBED_DIM}")
    return vectors


def embed_query(question: str) -> list[float]:
    """Vectorul pentru o intrebare (cu instructiunea in fata)."""
    return embed([QUERY_INSTRUCTION + question])[0]


def chat(system: str, user: str, temperature: float = 0.2) -> str:
    """Trimite un mesaj la modelul de limbaj si intoarce raspunsul ca text.

    system = regulile pentru model (cum sa se comporte)
    user   = mesajul propriu-zis (intrebarea + fragmentele)
    """
    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json=_chat_payload(system, user, temperature, stream=False),
        timeout=600,
    )
    response.raise_for_status()
    return response.json()["message"]["content"].strip()


def chat_stream(system: str, user: str, temperature: float = 0.2) -> Iterator[str]:
    """La fel ca chat(), dar intoarce raspunsul bucata cu bucata, pe masura ce e generat.

    Cu "stream": True, Ollama trimite cate un rand JSON pentru fiecare bucata de text:
        {"message": {"content": "Dun"}, "done": false}
        {"message": {"content": "ărea"}, "done": false}
        ...
        {"message": {"content": ""}, "done": true}
    """
    with requests.post(
        f"{OLLAMA_URL}/api/chat",
        json=_chat_payload(system, user, temperature, stream=True),
        stream=True,  # requests nu mai asteapta tot raspunsul; il citim pe masura ce soseste
        timeout=600,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line:
                continue
            data = json.loads(line)
            piece = data.get("message", {}).get("content", "")
            if piece:
                yield piece  # "yield" = functia devine generator: da cate o valoare, pe rand
            if data.get("done"):
                break


def _chat_payload(system: str, user: str, temperature: float, stream: bool) -> dict:
    return {
        "model": LLM_MODEL,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": stream,
        "think": False,    # qwen3 poate "gandi cu voce tare"; oprit = mult mai rapid
        "options": {"temperature": temperature},  # mic = raspunsuri mai sigure, mai putin inventive
    }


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
