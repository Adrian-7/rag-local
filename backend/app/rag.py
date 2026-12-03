"""RAG = Retrieval (cautare) + Augmented (adaugam context) + Generation (generam raspunsul)."""
from collections.abc import Iterator
from dataclasses import dataclass

from app.ollama_client import chat, chat_stream
from app.repository import SearchResult, search

SYSTEM_PROMPT = """Esti un asistent care raspunde DOAR pe baza fragmentelor primite.
Reguli:
- Raspunde in limba intrebarii, clar si concis.
- Foloseste numai informatia din fragmente. Nu inventa nimic.
- Daca fragmentele nu contin raspunsul, spune exact: "Nu am gasit informatia in documente."
- La final, indica sursele folosite, de exemplu: Surse: [1], [3]."""

# Fragmentele cu similaritate mai mica de atat sunt considerate fara legatura cu intrebarea.
MIN_SIMILARITY = 0.3


@dataclass
class Answer:
    answer: str
    sources: list[SearchResult]


def build_prompt(question: str, fragments: list[SearchResult]) -> str:
    """Pune fragmentele numerotate si intrebarea intr-un singur text pentru model."""
    context = "\n\n".join(
        f"[{i}] (sursa: {f.source})\n{f.content}" for i, f in enumerate(fragments, start=1)
    )
    return f"Fragmente:\n{context}\n\nIntrebare: {question}"


def answer(question: str, k: int = 5) -> Answer:
    # 1. Retrieval: cautam fragmentele cele mai apropiate
    fragments = retrieve(question, k)
    if not fragments:
        return Answer(NOT_FOUND, [])

    # 2. Augmented: construim promptul cu fragmentele
    prompt = build_prompt(question, fragments)

    # 3. Generation: modelul formuleaza raspunsul
    return Answer(chat(SYSTEM_PROMPT, prompt), fragments)


NOT_FOUND = "Nu am gasit informatia in documente."


def retrieve(question: str, k: int) -> list[SearchResult]:
    # Pastram fragmentul daca e apropiat ca sens SAU contine cuvinte exacte din intrebare
    # (ex. un cod sau un nume rar, la care vectorii pot da o similaritate mica).
    return [f for f in search(question, k) if f.similarity >= MIN_SIMILARITY or f.keyword_match]


def answer_stream(question: str, k: int = 5) -> tuple[list[SearchResult], Iterator[str]]:
    """Ca answer(), dar raspunsul vine bucata cu bucata.

    Intoarce (fragmente, generator_de_text): fragmentele le stim imediat,
    textul soseste pe masura ce modelul il scrie.
    """
    fragments = retrieve(question, k)
    if not fragments:
        return [], iter([NOT_FOUND])
    return fragments, chat_stream(SYSTEM_PROMPT, build_prompt(question, fragments))


if __name__ == "__main__":
    import time

    from app.repository import add_document, delete_document

    fragmente = [
        "Bucurestiul este capitala Romaniei si are aproximativ 1,7 milioane de locuitori.",
        "Dunarea are 2850 km si se varsa in Marea Neagra printr-o delta, in Romania.",
        "Delta Dunarii este declarata rezervatie a biosferei din 1990.",
        "Python a fost creat de Guido van Rossum si lansat in 1991.",
    ]
    doc_id = add_document("demo.txt", "txt", fragmente, title="Demo")
    try:
        for intrebare in [
            "Cat de lunga este Dunarea si unde se varsa?",
            "Cine este presedintele Frantei?",
        ]:
            start = time.time()
            rez = answer(intrebare, k=3)
            print(f"Intrebare: {intrebare}")
            print(f"Raspuns ({time.time() - start:.1f}s):\n{rez.answer}")
            print("Fragmente folosite:", [f"{s.source}#{s.chunk_index} ({s.similarity:.2f})" for s in rez.sources])
            print("-" * 60)
    finally:
        delete_document(doc_id)  # "finally" ruleaza si daca apare o eroare
