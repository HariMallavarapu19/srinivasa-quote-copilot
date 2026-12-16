# Srinivasa Shop Copilot (`srinivasa-quote-copilot`)

A bilingual (**Telugu + Simple English**) counter quotation, self-service inventory, and balance-ledger system built for **Sri Srinivasa Plywood, Hardware & Electricals (Dondavaram, Andhra Pradesh)**.

## Key Engineering Features
- **Zero-Hardcode Dynamic Catalog (`SQLite`):** Shop owners add, edit, bulk-import (CSV), and delete items with English/Telugu names, exact shelf/rack locations, dealer cost vs. selling rate margins, and stock counts without code changes.
- **3-Node LangGraph Workflow (`extract` -> `validate` -> `calculate`):** Parses Telugu voice (`Web Speech API`), Tenglish, and English orders into structured Pydantic v2 contracts using Gemini structured output (with an offline token-similarity fallback parser), flags missing dimensions, and computes exact rupee totals and margins deterministically.
- **Unlisted Item & Inline Quote Editing:** Handles custom items mid-quote, supports inline line-item edits before finalizing, and saves new items to the catalog in one click.
- **A4 PDF Bills & Partial Balance Ledger (`fpdf2`):** Generates printable A4 quotes/invoices, formats Telugu WhatsApp summaries, and tracks partial advance/balance payments.

## Quickstart
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -v
uvicorn app.main:app --reload