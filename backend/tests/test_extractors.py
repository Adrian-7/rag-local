"""Teste pentru extragerea textului din fisiere si pagini web."""
from pathlib import Path

import pytest

from app import extractors
from app.extractors import clean_text, extract_file, extract_url

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


# ---------- clean_text ----------

def test_clean_text_spatii_multiple():
    assert clean_text("unu    doi\t\ttrei") == "unu doi trei"


def test_clean_text_randuri_goale():
    assert clean_text("a\n\n\n\n\nb") == "a\n\nb"


def test_clean_text_referinte_si_caractere_invizibile():
    assert clean_text("﻿Delta[12] Dunarii[3]") == "Delta Dunarii"


# ---------- Fisiere ----------

def test_txt_utf8_cu_diacritice():
    r = extract_file(SAMPLES / "dunarea.txt")
    assert r.source_type == "txt"
    assert "Izvorăște" in r.text


def test_txt_cp1250(tmp_path):
    # tmp_path = un folder temporar oferit de pytest, sters automat dupa test.
    f = tmp_path / "vechi.txt"
    f.write_bytes("Bucureşti şi Ţara".encode("cp1250"))
    assert extract_file(f).text == "Bucureşti şi Ţara"


def test_docx_include_tabele():
    r = extract_file(SAMPLES / "orase.docx")
    assert r.source_type == "docx"
    assert r.title == "Orase din Romania"
    assert "Cluj-Napoca | 290 de mii" in r.text


def test_pdf_toate_paginile():
    r = extract_file(SAMPLES / "python.pdf")
    assert r.source_type == "pdf"
    assert "Guido van Rossum" in r.text   # pagina 1
    assert "Monty Python" in r.text       # pagina 2


def test_extensie_nesuportata(tmp_path):
    f = tmp_path / "poza.png"
    f.write_bytes(b"x")
    with pytest.raises(ValueError, match="nesuportat"):
        extract_file(f)


# ---------- URL (fara internet: inlocuim requests.get cu un raspuns fals) ----------

class FakeResponse:
    def __init__(self, html: str):
        self.text = html
        self.apparent_encoding = "utf-8"
        self.encoding = "utf-8"

    def raise_for_status(self):
        pass


def test_url_pastreaza_doar_continutul(monkeypatch):
    html = """
    <html><head><title>Pagina test</title><script>alert(1)</script></head>
    <body>
      <nav>Meniu Acasa Contact</nav>
      <main>
        <h1>Titlu</h1>
        <p>Primul paragraf cu un <a href="#">link</a> in mijloc.</p>
        <p>Al doilea paragraf.</p>
      </main>
      <footer>Copyright</footer>
    </body></html>
    """
    # monkeypatch inlocuieste temporar o functie; dupa test revine automat la cea reala.
    monkeypatch.setattr(extractors.requests, "get", lambda *a, **kw: FakeResponse(html))

    r = extract_url("https://exemplu.ro")

    assert r.source_type == "url"
    assert r.title == "Pagina test"
    assert "Primul paragraf cu un link in mijloc." in r.text  # linkul nu rupe propozitia
    assert "Al doilea paragraf." in r.text
    for gunoi in ("Meniu", "Copyright", "alert"):
        assert gunoi not in r.text
