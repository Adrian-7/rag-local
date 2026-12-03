# RAG local cu Ollama + PostgreSQL (pgvector)

Proiect de învățare: un sistem RAG (Retrieval-Augmented Generation) 100% gratuit și local.

## Ce face
1. **Ingestie** – extrage text din PDF, DOCX, TXT și URL-uri.
2. **Chunking** – împarte textul în fragmente mici.
3. **Embeddings** – transformă fiecare fragment într-un vector cu Ollama (`qwen3-embedding:0.6b`).
4. **Stocare** – salvează vectorii în PostgreSQL cu extensia `pgvector`.
5. **Căutare** – la o întrebare, găsește fragmentele cele mai apropiate.
6. **Răspuns** – un LLM local (`qwen3:1.7b`) formulează răspunsul pe baza fragmentelor.

## Tehnologii
- Python (backend)
- PostgreSQL + pgvector (în Docker)
- Ollama (rulează local pe Windows)
- Docker Compose
