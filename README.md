# matn.antiplagiat.uz — O‘zbek Alifbo Konvertori

O‘zbek tili uchun **Eski lotin (1995)**, **Yangi lotin (Ö, Ğ, Ş, Ç)** va **Kirill** alifbolari o‘rtasida kontekstual matn va fayl konvertori hamda imlo tekshiruvi platformasi.

## Tuzilma

- `public/` — Frontend (HTML/CSS/JS, `Onest` lokal shriftlari, Web Worker `worker.js`, `translit.js`)
- `backend/` — FastAPI server (`server.py`, `processor.py`, `spellcheck.py`, `translit.py`, `billing.py`, `archiver.py`)
- `dicts/` — O‘zbek lotin va kirill Hunspell imlo lug‘atlari
- `tests/` — Transliteratsiya birlik testlari (`node tests/translit.test.js`)

## Ishga tushirish

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn pymupdf python-docx pdf2docx reportlab hunspell
uvicorn server:app --host 127.0.0.1 --port 8010 --app-dir backend
```

Testlar:

```bash
node tests/translit.test.js
```
