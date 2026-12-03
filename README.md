# RAG local cu Ollama + PostgreSQL (pgvector)

Proiect de învățare: un sistem RAG (Retrieval-Augmented Generation) 100% gratuit și local.

## Ce face
1. **Ingestie** – extrage text din PDF, DOCX, TXT și URL-uri.
2. **Chunking** – împarte textul în fragmente de ~1000 de caractere, cu suprapunere.
3. **Embeddings** – transformă fiecare fragment într-un vector cu Ollama (`qwen3-embedding:0.6b`).
4. **Stocare** – salvează vectorii în PostgreSQL cu extensia `pgvector`.
5. **Căutare** – la o întrebare, găsește fragmentele cele mai apropiate.
6. **Răspuns** – un LLM local (`qwen3:1.7b`) formulează răspunsul pe baza fragmentelor.

## Structura
```
rag-local/
├── docker-compose.yml      # porneste baza de date (db) si API-ul (api)
├── .env.example            # model pentru .env (parole, modele)
├── db/init.sql             # activeaza extensia vector la prima pornire
├── samples/                # fisiere de proba
└── backend/
    ├── Dockerfile          # cum se construieste imaginea API-ului
    ├── requirements.txt
    └── app/
        ├── config.py         # setarile (din .env)
        ├── db.py             # conexiunea la Postgres
        ├── schema.sql        # tabelele documents si chunks
        ├── init_db.py        # aplica schema
        ├── ollama_client.py  # embed() si chat()
        ├── extractors.py     # text din txt/pdf/docx/url
        ├── chunking.py       # imparte textul in fragmente
        ├── repository.py     # salvare / cautare in baza
        ├── ingest.py         # extrage -> imparte -> salveaza
        ├── rag.py            # cauta -> prompt -> raspuns
        └── main.py           # API-ul FastAPI
```

## Pornire

Cerințe: Docker Desktop și [Ollama](https://ollama.com) instalate pe Windows.

```powershell
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:1.7b
copy .env.example .env      # apoi schimba parola din .env
docker compose up -d --build
```

Deschide **http://localhost:8000/docs** pentru a încărca documente și a pune întrebări.

Oprire: `docker compose down` (datele rămân în volumul `pgdata`).

## Dezvoltare fără Docker (doar pentru API)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
docker compose up -d db
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Teste

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
cd backend
..\.venv\Scripts\python.exe -m pytest                        # toate testele
..\.venv\Scripts\python.exe -m pytest -m "not integration"   # doar cele rapide, fara Postgres/Ollama
```
