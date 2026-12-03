"""Teste pentru API. TestClient trimite cereri HTTP direct la aplicatie, fara server pornit.
Functiile care ating baza de date / Ollama sunt inlocuite cu versiuni false."""
import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import main
from app.ingest import IngestResult
from app.rag import Answer
from app.repository import SearchResult

SURSA = SearchResult(document_id=1, source="doc.txt", chunk_index=0, content="Text", similarity=0.87654)


@pytest.fixture
def client():
    # Fara "with": nu ruleaza lifespan (init_db), deci nu e nevoie de baza de date.
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_lista_documente(client, monkeypatch):
    monkeypatch.setattr(main.repository, "list_documents",
                        lambda: [(1, "a.pdf", "pdf", "Titlu", 3, datetime(2026, 1, 1))])
    r = client.get("/documents")

    assert r.status_code == 200
    assert r.json()[0] == {"id": 1, "source": "a.pdf", "source_type": "pdf", "title": "Titlu",
                           "chunks": 3, "created_at": "2026-01-01T00:00:00"}


def test_upload_tip_nesuportat(client):
    r = client.post("/documents/file", files={"file": ("poza.png", b"abc")})
    assert r.status_code == 400
    assert "nesuportat" in r.json()["detail"]


def test_upload_foloseste_numele_original(client, monkeypatch):
    primit = {}

    def fake_ingest(path, display_name=None):
        primit["continut"] = open(path, encoding="utf-8").read()
        return IngestResult(7, display_name, "titlu", 2, 0.5)

    monkeypatch.setattr(main, "ingest", fake_ingest)
    r = client.post("/documents/file", files={"file": ("notite.txt", "salut".encode())})

    assert r.status_code == 200
    assert r.json()["source"] == "notite.txt"
    assert primit["continut"] == "salut"


def test_url_invalid(client):
    assert client.post("/documents/url", json={"url": "nu-e-url"}).status_code == 422


def test_ask_intrebare_prea_scurta(client):
    assert client.post("/ask", json={"question": "a"}).status_code == 422


def test_ask(client, monkeypatch):
    monkeypatch.setattr(main, "answer", lambda q, k: Answer("Raspunsul", [SURSA]))
    r = client.post("/ask", json={"question": "Ce scrie?", "k": 2})

    assert r.status_code == 200
    data = r.json()
    assert data["answer"] == "Raspunsul"
    assert data["sources"][0]["similarity"] == 0.877  # rotunjit la 3 zecimale


def test_ask_stream_trimite_evenimentele_in_ordine(client, monkeypatch):
    monkeypatch.setattr(main, "answer_stream", lambda q, k: ([SURSA], iter(["Bun", "ă ", "ziua"])))
    r = client.post("/ask/stream", json={"question": "Salut?"})

    assert r.headers["content-type"] == "application/x-ndjson"
    events = [json.loads(line) for line in r.text.splitlines()]
    assert [e["type"] for e in events] == ["sources", "token", "token", "token", "done"]
    assert "".join(e["text"] for e in events if e["type"] == "token") == "Bună ziua"


def test_ask_stream_eroare_devine_eveniment(client, monkeypatch):
    def crapa(q, k):
        raise RuntimeError("Ollama nu raspunde")

    monkeypatch.setattr(main, "answer_stream", crapa)
    events = [json.loads(line) for line in client.post("/ask/stream", json={"question": "Salut?"}).text.splitlines()]

    assert events == [{"type": "error", "message": "Ollama nu raspunde"}]
