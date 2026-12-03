"""Creeaza tabelele din schema.sql.

Rulare: python -m app.init_db
"""
from pathlib import Path

from app.db import get_connection

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def init_db() -> None:
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with get_connection() as conn:
        conn.execute(sql)
    # La iesirea din "with", psycopg face automat COMMIT (salveaza modificarile).


if __name__ == "__main__":
    init_db()
    print("Schema aplicata.")
