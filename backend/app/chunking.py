"""Impartirea unui text lung in fragmente (chunks) pentru embeddings.

De ce? Un vector rezuma sensul unui text. Pentru un text prea lung, sensul se "dilueaza",
iar cautarea devine imprecisa. Fragmentele de ~1000 de caractere (~150-200 de cuvinte)
sunt un compromis bun intre context si precizie.

Cum? Respectam structura textului, in ordinea asta:
  paragrafe -> propozitii -> cuvinte
si unim bucatile mici pana aproape de CHUNK_SIZE.
Ultimele propozitii dintr-un fragment se repeta la inceputul urmatorului (OVERLAP),
ca o idee aflata la granita sa nu fie taiata in doua.
"""
import re

CHUNK_SIZE = 1000  # caractere maxim pe fragment
OVERLAP = 150      # cate caractere de la finalul fragmentului anterior se repeta

SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


def _split_long(text: str, size: int) -> list[str]:
    """Imparte un paragraf prea lung in propozitii, iar propozitiile prea lungi in cuvinte."""
    if len(text) <= size:
        return [text]

    pieces: list[str] = []
    for sentence in SENTENCE_END.split(text):
        if len(sentence) <= size:
            pieces.append(sentence)
            continue
        # Propozitie uriasa (ex. tabel lipit intr-un rand): o taiem pe cuvinte.
        current = ""
        for word in sentence.split():
            if current and len(current) + 1 + len(word) > size:
                pieces.append(current)
                current = word
            else:
                current = f"{current} {word}".strip()
        if current:
            pieces.append(current)
    return pieces


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> list[str]:
    # 1. Unitati mici: paragrafe, sau propozitii daca paragraful e prea lung.
    units: list[str] = []
    for paragraph in text.split("\n\n"):
        paragraph = paragraph.strip()
        if paragraph:
            units.extend(_split_long(paragraph, size))

    # 2. Le unim in fragmente pana la "size" caractere.
    chunks: list[str] = []
    current: list[str] = []
    length = 0
    for unit in units:
        if current and length + len(unit) + 1 > size:
            chunks.append("\n".join(current))
            # 3. Suprapunere: pastram ultimele unitati care incap in "overlap".
            tail: list[str] = []
            tail_len = 0
            for u in reversed(current):
                if tail_len + len(u) > overlap:
                    break
                tail.insert(0, u)
                tail_len += len(u) + 1
            if tail_len + len(unit) + 1 > size:
                tail, tail_len = [], 0  # nu incape si suprapunerea: renuntam la ea
            current, length = tail, tail_len
        current.append(unit)
        length += len(unit) + 1

    if current:
        chunks.append("\n".join(current))
    return chunks


if __name__ == "__main__":
    import sys

    from app.extractors import extract_file, extract_url

    source = sys.argv[1]
    extracted = extract_url(source) if source.startswith("http") else extract_file(source)
    chunks = split_text(extracted.text)
    print(f"{len(extracted.text)} caractere -> {len(chunks)} fragmente")
    print("lungimi:", [len(c) for c in chunks])
    for i, c in enumerate(chunks[:2]):
        print(f"\n--- fragment {i} ---\n{c}")
