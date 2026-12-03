"""Test de integrare: tot drumul, cu Postgres si Ollama reale.

Se sare automat (skip) daca serviciile nu sunt pornite.
Rulare doar a lui: pytest -m integration
"""
from pathlib import Path

import pytest
import requests

from app.config import OLLAMA_URL

pytestmark = pytest.mark.integration  # eticheta pentru toate testele din fisier

SAMPLES = Path(__file__).resolve().parents[2] / "samples"
TEST_SOURCE = "__pytest_python.pdf"  # nume special, ca sa nu atingem documentele reale


def services_up() -> bool:
    try:
        from app.db import get_connection

        with get_connection() as conn:
            conn.execute("SELECT 1")
        requests.get(OLLAMA_URL, timeout=2).raise_for_status()
        return True
    except Exception:
        return False


@pytest.fixture(scope="module")
def ingested_doc():
    if not services_up():
        pytest.skip("Postgres sau Ollama nu sunt pornite")

    from app.ingest import ingest
    from app.init_db import init_db
    from app.repository import delete_by_source

    init_db()
    result = ingest(str(SAMPLES / "python.pdf"), display_name=TEST_SOURCE)
    yield result               # aici ruleaza testele
    delete_by_source(TEST_SOURCE)  # curatenie dupa teste, chiar daca un test a picat


def test_ingest_salveaza_fragmente(ingested_doc):
    assert ingested_doc.chunks >= 1
    assert ingested_doc.source == TEST_SOURCE


def test_cautarea_gaseste_documentul(ingested_doc):
    from app.repository import search

    results = search("Cine a creat limbajul Python?", k=10)
    ours = [r for r in results if r.source == TEST_SOURCE]

    assert ours, "documentul de test nu a fost gasit"
    assert ours[0].similarity > 0.5
    assert "Guido van Rossum" in ours[0].content


def test_cautarea_hibrida_marcheaza_cuvintele_exacte(ingested_doc):
    from app.repository import search

    ours = [r for r in search("Guido van Rossum", k=10) if r.source == TEST_SOURCE]
    assert ours and ours[0].keyword_match


def test_cautarea_ignora_diacriticele(ingested_doc):
    from app.repository import search

    # PDF-ul scrie "lansata" fara diacritice; intrebam cu diacritice.
    ours = [r for r in search("lansată", k=10) if r.source == TEST_SOURCE]
    assert ours and ours[0].keyword_match
