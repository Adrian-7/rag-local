"""Ingestia: sursa (fisier sau URL) -> text -> fragmente -> vectori -> baza de date.

Rulare: python -m app.ingest <fisier sau URL> [<fisier sau URL> ...]
"""
import time
from dataclasses import dataclass
from pathlib import Path

from app.chunking import split_text
from app.extractors import extract_file, extract_url
from app.repository import add_document, delete_by_source


@dataclass
class IngestResult:
    document_id: int
    source: str
    title: str
    chunks: int
    seconds: float


def is_url(source: str) -> bool:
    return source.startswith(("http://", "https://"))


def ingest(source: str, display_name: str | None = None) -> IngestResult:
    """Incarca o sursa in baza. Daca exista deja, o inlocuieste (nu face dubluri).

    display_name = cum apare sursa in baza (ex. numele original al unui fisier urcat).
    """
    start = time.time()

    # 1. Extragere
    extracted = extract_url(source) if is_url(source) else extract_file(source)
    if not extracted.text:
        raise ValueError(f"Nu am gasit text in {source}")

    # 2. Chunking
    chunks = split_text(extracted.text)

    # 3. Salvare (embeddings + insert). Mai intai stergem versiunea veche, daca exista.
    name = display_name or (source if is_url(source) else Path(source).name)
    delete_by_source(name)
    doc_id = add_document(name, extracted.source_type, chunks, title=extracted.title)

    return IngestResult(doc_id, name, extracted.title, len(chunks), time.time() - start)


if __name__ == "__main__":
    import sys

    for src in sys.argv[1:]:
        r = ingest(src)
        print(f"OK  #{r.document_id}  {r.source}  ({r.chunks} fragmente, {r.seconds:.1f}s)  {r.title!r}")
