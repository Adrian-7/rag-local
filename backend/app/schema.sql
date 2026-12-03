-- Schema bazei de date. Se poate rula de cate ori vrem: "IF NOT EXISTS" nu strica nimic existent.

CREATE EXTENSION IF NOT EXISTS vector;

-- Un rand = o sursa incarcata (un fisier PDF/DOCX/TXT sau un URL).
CREATE TABLE IF NOT EXISTS documents (
    id          SERIAL PRIMARY KEY,
    source      TEXT NOT NULL,              -- numele fisierului sau URL-ul
    source_type TEXT NOT NULL,              -- 'pdf', 'docx', 'txt', 'url'
    title       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Un rand = un fragment de text dintr-un document, impreuna cu vectorul lui.
CREATE TABLE IF NOT EXISTS chunks (
    id          BIGSERIAL PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,           -- pozitia fragmentului in document (0, 1, 2...)
    content     TEXT NOT NULL,              -- textul fragmentului
    embedding   VECTOR(1024) NOT NULL,      -- qwen3-embedding:0.6b produce 1024 de numere
    UNIQUE (document_id, chunk_index)
);

-- Index HNSW: face cautarea "cei mai apropiati vectori" rapida, chiar si cu multe fragmente.
-- vector_cosine_ops = comparam vectorii dupa distanta cosinus (unghiul dintre ei).
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);

-- ---------- Cautare dupa cuvinte (full-text search) ----------

-- unaccent scoate diacriticele: "Dunării" -> "Dunarii", ca sa gasim si cand scriem fara diacritice.
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Postgres cere ca o coloana generata sa foloseasca doar functii IMMUTABLE (acelasi rezultat mereu).
-- unaccent() nu e marcata asa, deci o "impachetam" intr-o functie care este.
CREATE OR REPLACE FUNCTION f_unaccent(text) RETURNS text
    LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
    AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$;

-- tsvector = lista cuvintelor din fragment, pregatita pentru cautare.
-- GENERATED ... STORED = Postgres o calculeaza singur la fiecare INSERT (si pentru randurile existente).
-- 'simple' = fara stemming: pastram cuvintele exact (bun pentru nume, coduri, cifre).
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS content_tsv TSVECTOR
    GENERATED ALWAYS AS (to_tsvector('simple', f_unaccent(lower(content)))) STORED;

-- Index GIN: un "index invers" (cuvant -> fragmentele care il contin), ca la cuprinsul unei carti.
CREATE INDEX IF NOT EXISTS chunks_content_tsv_idx ON chunks USING gin (content_tsv);
