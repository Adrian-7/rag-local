"""API-ul web al aplicatiei RAG.

Pornire (din folderul backend):  uvicorn app.main:app --reload
Interfata web:                    http://localhost:8000
Pagina de test a API-ului:        http://localhost:8000/docs
"""
import json
import tempfile
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl

from app import repository
from app.extractors import EXTRACTORS
from app.ingest import IngestResult, ingest
from app.init_db import init_db
from app.rag import answer, answer_stream

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Codul de dinainte de "yield" ruleaza la pornire: ne asiguram ca tabelele exista.
    init_db()
    yield
    # Codul de dupa "yield" ar rula la oprire (nu avem nimic de inchis).


app = FastAPI(title="RAG local", description="Ollama + PostgreSQL/pgvector, 100% gratuit", lifespan=lifespan)


# ---------- Modele (forma datelor care intra si ies din API) ----------
# Pydantic verifica automat datele: daca lipseste un camp, API-ul raspunde cu eroare 422.

class DocumentOut(BaseModel):
    id: int
    source: str
    source_type: str
    title: str | None
    chunks: int
    created_at: datetime


class UrlIn(BaseModel):
    url: HttpUrl


class AskIn(BaseModel):
    question: str = Field(min_length=3, examples=["Cu cat creste anual Delta Dunarii?"])
    k: int = Field(default=4, ge=1, le=10, description="Cate fragmente sa caute")


class SourceOut(BaseModel):
    source: str
    chunk_index: int
    similarity: float
    content: str


class AskOut(BaseModel):
    answer: str
    sources: list[SourceOut]


# ---------- Endpoint-uri ----------

@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/documents", response_model=list[DocumentOut])
def list_documents():
    return [
        DocumentOut(id=r[0], source=r[1], source_type=r[2], title=r[3], chunks=r[4], created_at=r[5])
        for r in repository.list_documents()
    ]


@app.post("/documents/file", response_model=IngestResult)
def upload_file(file: UploadFile):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in EXTRACTORS:
        raise HTTPException(400, f"Tip nesuportat: '{suffix}'. Acceptam: {', '.join(EXTRACTORS)}")

    # Salvam fisierul primit intr-un fisier temporar, il procesam, apoi il stergem.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"upload{suffix}"
        path.write_bytes(file.file.read())
        try:
            return ingest(str(path), display_name=file.filename)
        except ValueError as e:
            raise HTTPException(400, str(e))


@app.post("/documents/url", response_model=IngestResult)
def add_url(body: UrlIn):
    try:
        return ingest(str(body.url))
    except Exception as e:  # pagina inexistenta, fara text, etc.
        raise HTTPException(400, f"Nu am putut procesa URL-ul: {e}")


@app.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int):
    repository.delete_document(document_id)


@app.post("/ask", response_model=AskOut)
def ask(body: AskIn):
    result = answer(body.question, k=body.k)
    return AskOut(
        answer=result.answer,
        sources=[
            SourceOut(source=s.source, chunk_index=s.chunk_index,
                      similarity=round(s.similarity, 3), content=s.content)
            for s in result.sources
        ],
    )


def _source_out(s) -> dict:
    return SourceOut(source=s.source, chunk_index=s.chunk_index,
                     similarity=round(s.similarity, 3), content=s.content).model_dump()


@app.post("/ask/stream")
def ask_stream(body: AskIn):
    """Raspunsul vine in timp real, ca NDJSON (cate un obiect JSON pe fiecare rand):

        {"type": "sources", "sources": [...]}     <- o data, la inceput
        {"type": "token", "text": "Dun"}          <- de mai multe ori
        {"type": "done"}                          <- la final
        {"type": "error", "message": "..."}       <- doar daca ceva crapa
    """
    def events():
        try:
            fragments, tokens = answer_stream(body.question, k=body.k)
            yield json.dumps({"type": "sources", "sources": [_source_out(s) for s in fragments]}) + "\n"
            for text in tokens:
                yield json.dumps({"type": "token", "text": text}, ensure_ascii=False) + "\n"
            yield json.dumps({"type": "done"}) + "\n"
        except Exception as e:  # raspunsul a inceput deja (cod 200), deci trimitem eroarea ca eveniment
            yield json.dumps({"type": "error", "message": str(e)}) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


# ---------- Interfata web ----------
# Montata ULTIMA: rutele API de mai sus au prioritate; orice alta adresa cauta un fisier in static/.
# html=True => "/" serveste automat index.html.
app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True), name="static")
