"""Conexiunea la baza de date PostgreSQL."""
import psycopg

from app.config import DATABASE_URL


def get_connection() -> psycopg.Connection:
    """Deschide o conexiune noua la Postgres."""
    return psycopg.connect(DATABASE_URL)


if __name__ == "__main__":
    # Test rapid: python -m app.db
    with get_connection() as conn:
        version = conn.execute("SELECT version()").fetchone()[0]
        ext = conn.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
        print("Conectat la:", version.split(",")[0])
        print("pgvector:", ext[0] if ext else "NU este instalat")
