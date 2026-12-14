# Kanak Traders — Architectural & Technical Decisions

## 1. Tech Stack & Dual-Mode Rendering
- **Decision**: **Flask (WSGI) + HTML/CSS/JS Web UI**.
- **Alternatives Considered**:
  - *FastAPI + `a2wsgi`*: Caused ASGI-to-WSGI event loop deadlocks on PythonAnywhere's WSGI workers.
  - *Tkinter / CustomTkinter*: Native Python desktop GUI, but dated look-and-feel, no browser/server deployment capability, and cumbersome grid/searchable-dropdown widgets.
  - *PySide6 / PyQt6*: Rich desktop widgets, but heavy binary size, LGPL/commercial licensing considerations, and desktop-only (cannot serve over a network/browser).
- **Rationale**: Using Flask with a clean single-page web UI runs natively on **PythonAnywhere** (WSGI) with zero `a2wsgi` deadlocks, while still supporting local execution (`python -m app.main`) and keeping all API routes, Pydantic validation, and `fpdf2` PDF generation identical.

## 2. Database Layer
- **Decision**: **MySQL** via **SQLAlchemy ORM + `pymysql`** (with configurable connection in `Database/db_config.json` and environment variables, plus automatic SQLite fallback if MySQL is unavailable during local development/testing).
- **Alternatives Considered**:
  - *Raw `mysql-connector-python`*: More boilerplate SQL, harder to maintain and migrate, no dialect abstraction.
  - *SQLite only*: Simpler for single-user, but lacks multi-user concurrency and standard client-server RDBMS capabilities expected in production.
- **Rationale**: SQLAlchemy + `pymysql` provides clean ORM models, parameterized queries (SQL injection protection), transaction management for master-detail Sale + SaleItems, and seamless MySQL connectivity.
- **Schema Constraint**: Strictly **no Hindi-related fields or columns** (e.g., `IteminHindi` is excluded).

## 3. PDF Generation Engine
- **Decision**: **`fpdf2`**.
- **Alternatives Considered**:
  - *`reportlab`*: Powerful but verbose low-level API and steeper learning curve for simple tabular invoices/challans.
  - *`weasyprint`*: HTML-to-PDF, but requires heavy native system libraries (Pango, Cairo, GObject) that complicate Windows `.exe` packaging with PyInstaller.
  - *`pypdf`*: Primarily for manipulating existing PDFs rather than generating structured reports from scratch.
- **Rationale**: `fpdf2` is pure Python, lightweight, PyInstaller-friendly, and ideal for generating crisp tabular **Delivery Challan** (no rates) and **Challan Rate** (with rates & totals) PDFs directly into `KanakTraders/Reports/`.

## 4. Packaging & Distribution
- **Decision**: **PyInstaller** (`KanakTraders.spec` + `build_exe.py`).
- **Alternatives Considered**:
  - *cx_Freeze / Nuitka*: Nuitka requires a C compiler toolchain and longer build times; cx_Freeze has less community support for bundling FastAPI + static assets.
- **Rationale**: PyInstaller cleanly bundles Python, FastAPI, `fpdf2`, `sqlalchemy`, `pymysql`, and `app/static/` into a single `KanakTraders.exe` alongside `Database/` and `Reports/` in the `KanakTraders/` output folder.


## 5. Strategic Shift: Cloud-First Deployment (EXE On Hold)
- **Decision**: Pause `.exe` (PyInstaller + PyWebView) packaging and target a cloud-hosted web application.
- **Hosting Evaluation**:
  - **PythonAnywhere**: Simple for WSGI/Flask/Django, but FastAPI (ASGI) requires extra setup or paid tiers for custom ASGI/always-on tasks, and free tier has outbound/worker limits.
  - **Render** *(Recommended for simplicity + free/low-cost start)*: Native ASGI (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`), automatic GitHub deploys, managed PostgreSQL/MySQL add-ons or external DB, zero server maintenance.
  - **Railway**: Very fast developer experience, native ASGI + built-in MySQL/PostgreSQL plugin in one project, usage-based pricing (~$5/mo hobby), great for persistent DB + FastAPI together.
  - **Fly.io**: Great performance and edge routing, but requires `Dockerfile` + `fly.toml` management and slightly steeper ops curve.
- **Recommendation**: Deploy FastAPI on **Render** or **Railway** (with Railway's built-in MySQL or Render + managed MySQL/PostgreSQL), using `uvicorn app.main:app`.

## 6. Phase 2 UI, Search & Print Decisions
- **Blank Fields by Default**: All form inputs start empty (`""`) with no `0.00` or `0.000` placeholders/defaults so users never accidentally save stale zeros.
- **Left-Aligned & 2-Decimal Auto-Formatting**: All text and numeric inputs are left-aligned; numeric/rate/amount fields format to `2` decimal places on `blur`/`change` (e.g., `100` -> `100.00`).
- **Identical Action Buttons**: All action buttons share a uniform CSS class with identical `width`, `height`, and `padding`.
- **Separate Search Window/Modal**: Every master/transaction form opens a dedicated Search modal (with live filter + click-to-load) rather than embedding search tables inline.
- **1/4th A4 Print Layout & White-Labeling**:
  - All `fpdf2` PDFs use `format=(105, 148.5)` (A6 portrait = 1/4th of A4: `105mm × 148.5mm`) with compact margins (`5mm`), readable small fonts (`7pt–10pt`), and proportional column widths.
  - All "Kanak Traders" / "For Kanak Traders" text is removed from every generated PDF.


## 7. Phase 3: Authentication, Ledgers & Grouped Navigation
- **Session-Based Authentication**:
  - Uses Flask's built-in signed cookie sessions (`app.secret_key`, configurable via `FLASK_SECRET_KEY`).
  - Credentials are configurable via `APP_USERNAME` (default `admin`) and `APP_PASSWORD` (default `admin123`), compared using `hmac.compare_digest`.
  - All `/api/*` routes (except `/api/health` and `/api/auth/login`) are protected by `@app.before_request`, returning `401` when unauthenticated.
- **Party Ledger & Balance Calculation**:
  - `Sale` and `Payment` increase Debit (receivable); `Purchase` and `Receipt` increase Credit (payable/settlement).
  - Running Balance = `Effective Opening Balance + Debit - Credit`. When `from_date` is specified, prior transactions are rolled into the effective opening balance.
  - **All Party Balance** includes every party with transactions or a non-zero opening balance.
- **Item Stock Ledger**:
  - `Purchase` is Inward (`+qty`) and `Sale` is Outward (`-qty`).
  - Running Stock = `Effective Opening Stock + In Qty - Out Qty`.


## WhatsApp Rate Bill PDF Sending (Meta WhatsApp Business Cloud API)
- **Integration**: Uses the official Meta WhatsApp Business Cloud API (`v21.0`) via `requests` in `app/services/whatsapp_service.py` (`POST /v21.0/{phone_id}/media` followed by `POST /v21.0/{phone_id}/messages` with `type="document"`).
- **Environment Variables**:
  - `WHATSAPP_TOKEN`: Permanent or temporary Meta System User / Sandbox access token.
  - `WHATSAPP_PHONE_ID`: WhatsApp Business Phone Number ID from the Meta Developer App Dashboard.
  - `WHATSAPP_COUNTRY_CODE`: Default `"91"` (prepended to 10-digit Indian mobile numbers).
- **Meta Developer Sandbox Setup**:
  1. Create a Meta App in the Meta for Developers portal and add the **WhatsApp** product.
  2. Copy the **Temporary Access Token** (or generate a System User token) into `WHATSAPP_TOKEN` and the **Phone Number ID** into `WHATSAPP_PHONE_ID`.
  3. Add recipient test phone numbers in the **WhatsApp > API Setup** panel before sending in sandbox mode.

---

## 9. Microsoft Access (`TallyAcc.mdb`) Data Migration & Table Mapping
- **Parser**: Pure-Python `access_parser` (with `mdb-export` / `pyodbc` support) so `.mdb` files import cleanly on macOS, Linux (PythonAnywhere), and Windows without requiring Microsoft Access drivers.
- **Security**: Protected by developer password `#Jee2022` (`POST /api/auth/import-mdb` and **Account ▾ → Import Old Data**); wrong password returns `403` `"Contact Raj Consultancy Services for accessing this feature"`. `*.mdb` and `TallyAcc.mdb` are gitignored.
- **Table Mapping** (imported in dependency order; duplicates and missing references skipped):
  - `HeadItemCategory` → `Category` (`categories`)
  - `HeadItem` → `Item` (`items`, linked to `Category`; `ItemInHindi` skipped)
  - `ClientMaster` → `Party` (`parties`, with `opening_debit`, `opening_credit`, `opening_balance = opening_debit - opening_credit`)
  - `SaleMaster` + `SaleDetails` → `Sale` + `SaleItem` (`sales`, `sale_items`)
  - `PurMaster` + `PurDetails` → `Purchase` + `PurchaseItem` (`purchases`, `purchase_items`)
  - `RecMaster` → `Receipt` (`receipts`)
  - `PayMaster` → `Payment` (`payments`)
- **Skipped Tables**: `tempcurst` and `tempitemtotal` (temporary runtime calculation tables).
