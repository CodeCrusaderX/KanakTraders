# Kanak Traders

A dual-mode (Cloud Web + Offline Windows `.exe`) accounting, inventory, billing, and reporting application built with **Python**, **Flask**, **SQLAlchemy**, **fpdf2**, and **HTML/CSS/JS**.

---

## Features
- **Masters (`Master ▾`)**:
  - **Category**: Alphabetical list, case-insensitive uniqueness, delete protection.
  - **Item**: Linked to Category, Sale Rate, Opening Stock, Remark, alphabetical list.
  - **Party**: Address (2 lines), City, State, Mobile No., Opening Debit & Opening Credit, Remark, alphabetical list.
- **Entries (Direct Top-Level Tabs: `Sale` | `Purchase` | `Receipt` | `Payment`)**:
  - **Sale**: Auto-numbered (`1, 2, 3...`), sticky working date, searchable Party & Item dropdowns, live `Old Balance` & `Grand Total`, keyboard-first `Enter` flow, `D.Challan` (no rates) & `Rate Bill` (with rates, Old Balance & Grand Total) 1/4th A4 direct printing, and **WhatsApp Rate Bill PDF** sending via Meta Cloud API.
  - **Purchase**: Same fast entry flow, auto-numbered, `Enter` to load past bills.
  - **Receipt Entry & Payment Entry**: Horizontal voucher layout with live **Current Bal**, auto-reset after Save, and 1/4th A4 voucher PDFs.
- **Reports (`Report ▾`)**:
  - **Sale Report & Purchase Report** (`DateWise`, `PartyWise`, `DateWisePartyWise` + Full A4 PDF).
  - **Sale Detail & Purchase Detail** (4 radio modes: `Complete`, `Date Wise Party Wise`, `Date Wise Item Wise`, `Date Wise Party Wise Item Wise`; Party & Item filters; clickable `Bill No.` drill-down; grouped **Party → Item** layout with blue `Item Total`, red `Party Total`, and `Grand Total` in web & Full A4 PDF).
  - **Party Statement** (1/4th A4 PDF, `No. | Date | Type | Remark | Debit | Credit | Balance`, rounded to whole rupees, `Page 1`, `Page 2`, ...).
  - **All Party Balance** (includes zero-balance parties, `High to Low` / `Low to High` sorting, Full A4 PDF).
  - **Item Statement** (1/4th A4 PDF) & **All Item Stock** (Category filter, Category Subtotals, `High to Low` / `Low to High` sorting, Full A4 PDF).
  - **Party by City** (manual City/Area search + Full A4 PDF).
- **Account (`Account ▾`)**:
  - Password-only login (clears session on page load/refresh), **Change Password** (persisted in DB), **Import Old Data** (developer-protected `.mdb` import), and **Logout**.

---

## Tech Stack
- **Backend**: Python 3.12, Flask, SQLAlchemy, Pydantic, `fpdf2`, `access-parser`, `requests`
- **Database**: SQLite (`KanakTraders/Database/kanak_traders.db`) or MySQL (`db_config.json`)
- **Frontend**: Vanilla HTML5, CSS3 (per-page color themes + responsive mobile/tablet support), JavaScript

---

## Running Locally
```bash
cd /Users/keshavlakhotia/Python/KanakTraders
source .venv/bin/activate
flask --app app.main run --port 8080 --debug
```
Open **http://127.0.0.1:8080/** (default demo password: `12345678`).

### Running Tests
```bash
APP_PASSWORD=admin123 .venv/bin/python -m pytest -v tests/test_e2e.py
```

---

## Deployment
- **PythonAnywhere**: Native Flask WSGI (`from app.main import app as application`).
- **Windows `.exe`**: Built automatically via GitHub Actions ([build-windows.yml](.github/workflows/build-windows.yml)) using PyInstaller ([KanakTraders.spec](KanakTraders/KanakTraders.spec)). Includes a pendrive watchdog that exits cleanly if `Database/` is detached.

---

## Key Documentation
- [Tasks.md](Tasks.md) — Phase-by-phase task tracker
- [Decisions.md](Decisions.md) — Architectural, print, and data migration decisions
- [KBM_Sanitary_Blueprint.md](KBM_Sanitary_Blueprint.md) — Complete application blueprint & UI/DB reference
