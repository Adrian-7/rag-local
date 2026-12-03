# Imaginea de baza: Python 3.13 pe un Linux Debian minimal ("slim" = fara extra).
FROM python:3.13-slim

# Python: fara fisiere .pyc si fara buffer la print (vedem log-urile imediat).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Folderul de lucru din container.
WORKDIR /app

# 1. Mai intai doar requirements.txt + instalare.
#    Docker tine minte fiecare pas (cache). Daca schimbam doar codul, nu mai reinstaleaza bibliotecile.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Apoi codul aplicatiei.
COPY app ./app

# Portul pe care asculta aplicatia in container.
EXPOSE 8000

# Comanda care porneste la rularea containerului.
# --host 0.0.0.0 = accepta conexiuni din afara containerului (nu doar din interior).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
