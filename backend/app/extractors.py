"""Extragerea textului din fisiere (TXT, PDF, DOCX) si din pagini web.

Fiecare functie intoarce un ExtractedText: textul curat + un titlu + tipul sursei.
"""
import re
from dataclasses import dataclass
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from pypdf import PdfReader


@dataclass
class ExtractedText:
    text: str
    title: str
    source_type: str  # 'txt', 'pdf', 'docx', 'url'


def clean_text(text: str) -> str:
    """Normalizeaza spatiile: fara spatii multiple, maxim un rand gol intre paragrafe."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[﻿​‎‏]", "", text)  # caractere invizibile
    text = re.sub(r"\[\d+\]", "", text)                 # referinte de tip [12] (Wikipedia)
    text = re.sub(r"[ \t ]+", " ", text)          # spatii/tab-uri multiple -> un spatiu
    text = re.sub(r" *\n *", "\n", text)               # spatii la inceput/sfarsit de rand
    text = re.sub(r"\n{3,}", "\n\n", text)             # 3+ randuri goale -> un paragraf
    return text.strip()


# ---------- Fisiere ----------

def extract_txt(path: Path) -> ExtractedText:
    raw = path.read_bytes()
    # Incercam UTF-8; fisierele vechi romanesti sunt adesea in cp1250 (Windows Central Europe).
    for encoding in ("utf-8-sig", "cp1250", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    return ExtractedText(clean_text(text), path.stem, "txt")


def extract_pdf(path: Path) -> ExtractedText:
    reader = PdfReader(path)
    # Fiecare pagina separat, apoi le unim cu rand gol intre ele.
    pages = [page.extract_text() or "" for page in reader.pages]
    text = clean_text("\n\n".join(pages))
    if not text:
        # PDF-urile scanate sunt doar imagini: nu au text de extras (ar trebui OCR).
        raise ValueError(f"PDF-ul '{path.name}' nu contine text (poate e scanat).")
    title = (reader.metadata.title if reader.metadata else None) or path.stem
    return ExtractedText(text, title, "pdf")


def extract_docx(path: Path) -> ExtractedText:
    doc = DocxDocument(path)
    parts = [p.text for p in doc.paragraphs]
    # Textul din tabele nu apare in doc.paragraphs, il luam separat, rand cu rand.
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))
    title = doc.core_properties.title or path.stem
    return ExtractedText(clean_text("\n".join(parts)), title, "docx")


EXTRACTORS = {
    ".txt": extract_txt,
    ".md": extract_txt,
    ".pdf": extract_pdf,
    ".docx": extract_docx,
}


def extract_file(path: str | Path) -> ExtractedText:
    """Alege extractorul potrivit dupa extensia fisierului."""
    path = Path(path)
    extractor = EXTRACTORS.get(path.suffix.lower())
    if extractor is None:
        raise ValueError(f"Tip de fisier nesuportat: {path.suffix} (acceptam {', '.join(EXTRACTORS)})")
    return extractor(path)


# ---------- Pagini web ----------

BLOCK_TAGS = ["p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6",
              "section", "blockquote", "pre", "table", "dd", "dt"]

def extract_url(url: str) -> ExtractedText:
    response = requests.get(url, timeout=30, headers={"User-Agent": "rag-local/0.1"})
    response.raise_for_status()
    response.encoding = response.apparent_encoding  # ghiceste corect diacriticele

    soup = BeautifulSoup(response.text, "html.parser")
    # Scoatem partile care nu sunt continut: scripturi, stiluri, meniuri, subsoluri.
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "aside", "form"]):
        tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else url
    # Daca pagina are <main> sau <article>, luam doar continutul principal.
    main = soup.find("main") or soup.find("article") or soup.body or soup

    # Rand nou doar dupa elementele "bloc" (paragrafe, titluri, liste...).
    # Linkurile si textul ingrosat raman in aceeasi propozitie.
    for br in main.find_all("br"):
        br.replace_with("\n")
    for block in main.find_all(BLOCK_TAGS):
        block.append("\n")
    text = clean_text(main.get_text())
    return ExtractedText(text, title, "url")


if __name__ == "__main__":
    # Rulare: python -m app.extractors <fisier sau URL>
    import sys

    for source in sys.argv[1:]:
        result = extract_url(source) if source.startswith(("http://", "https://")) else extract_file(source)
        print(f"=== {source}  [{result.source_type}]  titlu: {result.title!r}  ({len(result.text)} caractere)")
        print(result.text[:300])
        print()
