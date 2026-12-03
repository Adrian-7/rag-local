"""Conexiunea la baza de date PostgreSQL."""
import psycopg
from pgvector.psycopg import register_vector

from app.config import DATABASE_URL


def get_connection() -> psycopg.Connection:
    """Deschide o conexiune noua la Postgres, care stie sa lucreze cu vectori."""
    conn = psycopg.connect(DATABASE_URL)
    register_vector(conn)  # de acum, un numpy.array se trimite ca tip "vector"
    return conn


if __name__ == "__main__":
    # Test rapid: python -m app.db
    with get_connection() as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        ext = conn.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
        print("Conectat la:", version.split(",")[0])
        print("pgvector:", ext[0] if ext else "NU este instalat")
