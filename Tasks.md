# Kanak Traders — Phase 1 Tasks

Legend: `[ ]` Pending | `[/]` In Progress | `[x]` Completed

## 1. Discovery & Documentation
- [x] Inspect workspace and `FormDesignImages/`
- [x] Create `Tasks.md` with ordered, granular Phase 1 tasks
- [x] Create `Decisions.md` documenting architecture, database, UI, PDF, and packaging decisions

## 2. Project & Database Setup
- [x] Create `KanakTraders/` output directory structure (`Database/`, `Reports/`, `app/`, `build/`)
- [x] Create `requirements.txt` with pinned/compatible dependencies
- [x] Create `KanakTraders/Database/schema.sql` (MySQL schema for `items`, `parties`, `sales`, `sale_items` — no Hindi columns)
- [x] Create `KanakTraders/Database/init_db.py` and `app/db.py` (SQLAlchemy + PyMySQL with SQLite fallback for local dev/testing if MySQL is not running, configurable via `db_config.json` / env vars)

## 3. Backend API / Service Layer (FastAPI)
- [x] Create `app/models.py` (SQLAlchemy ORM models)
- [x] Create `app/schemas.py` (Pydantic request/response schemas with validation)
- [x] Create `app/routers/items.py` (CRUD + Search + Next Code for Item Master)
- [x] Create `app/routers/parties.py` (CRUD + Search + Next Code for Party Master)
- [x] Create `app/routers/sales.py` (CRUD + Search + Next Bill No + PDF generation triggers for Sale Form)
- [x] Create `app/main.py` (FastAPI app, static file serving, health check, dual-mode launcher)

## 4. Frontend UI (HTML/CSS/JS)
- [x] Create `app/static/index.html` (Navigation shell for Item Master, Party Master, Sale Form)
- [x] Create `app/static/styles.css` (Clean, desktop-grade business UI styling)
- [x] Implement **Item Master** view: Item Code, Item Name, Unit, Sale Rate, Purchase Rate, Opening Stock; buttons (`New`, `Save`, `Update`, `Delete`, `Clear`, `Search`, `Close`) + interactive table
- [x] Implement **Party Master** view: Party Code/ID, Party Name, Address, City/State, Mobile, GSTIN, Opening Balance, Party Type; buttons (`New`, `Save`, `Update`, `Delete`, `Clear`, `Search`, `Close`) + interactive table
- [x] Implement **Sale Form** view: Header (Bill No, Date, Party Name searchable dropdown auto-filling Address/Mobile/GSTIN, Payment Mode/Remarks), Line Items Grid (S.No., Item Name searchable dropdown auto-filling Unit & Rate, Qty, Rate, Amount), Totals (Total Qty, Sub Total, Discount/Other Charges, Net Total), buttons (`New`, `Save`, `Update`, `Delete`, `Clear`, `Search`, `Close`, `Delivery Challan`, `Challan Rate`)

## 5. PDF Reporting (`fpdf2`)
- [x] Create `app/services/pdf_service.py`
- [x] Implement **Delivery Challan** PDF (S.No | Item | Qty, no rates) saved to `KanakTraders/Reports/`
- [x] Implement **Challan Rate** PDF (S.No | Item | Qty | Rate | Amount + totals) saved to `KanakTraders/Reports/`

## 6. Packaging & Verification
- [x] Create `KanakTraders/KanakTraders.spec` and `build_exe.py` for PyInstaller
- [x] Write and run automated end-to-end tests (`tests/test_e2e.py`) covering Item Master, Party Master, Sale Form, and PDF generation
- [x] Verify all buttons, validations, and outputs; update `Tasks.md` to `[x]`

## Phase 1.1: UI Layout Replica & Polish
- [x] Inspect all 8 reference images in `/tmp/form_images/` to document exact vertical layout, field order, labels, and button placement
- [x] Refactor `app/static/styles.css` for vertical form stacking, classic desktop form proportions, and vertically stacked Sale totals
- [x] Refactor **Item Master** in `app/static/index.html` to match the vertical reference layout
- [x] Refactor **Party Master** in `app/static/index.html` to match the vertical reference layout
- [x] Refactor **Sale Form** in `app/static/index.html` (and `app/static/app.js` if needed) to match the vertical reference layout and vertically stacked totals
- [x] Run `pytest -v tests/test_e2e.py` using `.venv/bin/pytest` and verify all tests pass
