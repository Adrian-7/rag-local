# Fisiere de proba

Fisiere mici pentru testarea extragerii textului:

- `dunarea.txt` – text UTF-8 cu diacritice
- `orase.docx` – Word cu un paragraf si un tabel
- `python.pdf` – PDF cu 2 pagini

Test (din folderul `backend`):

```powershell
..\.venv\Scripts\python.exe -m app.extractors ..\samples\dunarea.txt ..\samples\orase.docx ..\samples\python.pdf
```
