"""Teste pentru logica RAG. Cautarea si modelul sunt inlocuite cu versiuni false (mock),
ca sa testam doar logica noastra, rapid si fara Postgres/Ollama."""
from app import rag
from app.repository import SearchResult


def fragment(text: str, similarity: float, source: str = "doc.txt", index: int = 0) -> SearchResult:
    return SearchResult(document_id=1, source=source, chunk_index=index, content=text, similarity=similarity)


def test_build_prompt_numeroteaza_fragmentele():
    prompt = rag.build_prompt("Intrebarea?", [fragment("Text A", 0.9, "a.pdf"), fragment("Text B", 0.8, "b.pdf")])

    assert "[1] (sursa: a.pdf)\nText A" in prompt
    assert "[2] (sursa: b.pdf)\nText B" in prompt
    assert prompt.endswith("Intrebare: Intrebarea?")


def test_fragmentele_slabe_sunt_ignorate(monkeypatch):
    monkeypatch.setattr(rag, "search", lambda q, k: [fragment("bun", 0.8), fragment("slab", 0.1)])
    primit = {}

    def fake_chat(system, user):
        primit["prompt"] = user
        return "raspuns"

    monkeypatch.setattr(rag, "chat", fake_chat)
    result = rag.answer("intrebare")

    assert result.answer == "raspuns"
    assert [s.content for s in result.sources] == ["bun"]
    assert "slab" not in primit["prompt"]  # modelul nu vede fragmentul slab


def test_fragment_slab_dar_cu_cuvinte_exacte_este_pastrat(monkeypatch):
    rar = fragment("brotacul verde de copac (Hyla arborea)", 0.1)
    rar.keyword_match = True
    monkeypatch.setattr(rag, "search", lambda q, k: [rar, fragment("fara legatura", 0.1)])
    monkeypatch.setattr(rag, "chat", lambda system, user: "ok")

    assert [s.content for s in rag.answer("Hyla arborea?").sources] == [rar.content]


def test_fara_fragmente_nu_apeleaza_modelul(monkeypatch):
    monkeypatch.setattr(rag, "search", lambda q, k: [fragment("fara legatura", 0.05)])

    def chat_interzis(*args):
        raise AssertionError("Modelul nu trebuia apelat")

    monkeypatch.setattr(rag, "chat", chat_interzis)
    monkeypatch.setattr(rag, "chat_stream", chat_interzis)

    assert rag.answer("x").answer == rag.NOT_FOUND

    sources, tokens = rag.answer_stream("x")
    assert sources == []
    assert "".join(tokens) == rag.NOT_FOUND


def test_answer_stream_da_sursele_si_textul_pe_bucati(monkeypatch):
    monkeypatch.setattr(rag, "search", lambda q, k: [fragment("Dunarea are 2850 km.", 0.7)])
    monkeypatch.setattr(rag, "chat_stream", lambda system, user: iter(["Are ", "2850 ", "km."]))

    sources, tokens = rag.answer_stream("Cat de lunga e Dunarea?")

    assert len(sources) == 1
    assert list(tokens) == ["Are ", "2850 ", "km."]
