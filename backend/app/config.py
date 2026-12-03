"""Toate setarile proiectului, intr-un singur loc.

Valorile vin din fisierul .env (sau din variabilele de mediu ale containerului).
"""
import os

from dotenv import load_dotenv

# Cauta fisierul .env in folderul curent si in parinti, si il incarca.
load_dotenv()

POSTGRES_USER = os.getenv("POSTGRES_USER", "rag")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "")
POSTGRES_DB = os.getenv("POSTGRES_DB", "rag")
# "localhost" cand rulam pe Windows; "db" cand rulam in Docker (numele serviciului).
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))

DATABASE_URL = (
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)
