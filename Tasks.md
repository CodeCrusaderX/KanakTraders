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


## Phase 2: Cloud-First Refactor & Expansion
### 1. Documentation & Cloud Hosting
- [x] Update `Tasks.md` with Phase 2 tasks in strict implementation order
- [x] Update `Decisions.md` with cloud hosting evaluation (PythonAnywhere vs Render/Railway/Fly.io), 1/4th A4 print layout, white-labeling, global formatting, and separate search window decisions

### 2. Global Rules & Shared Infrastructure
- [x] Blank fields by default across all forms (no `0.00`, `0.000`, or pre-filled defaults)
- [x] Left-aligned text & numeric inputs; auto-format numeric/amount/rate fields to 2 decimal places on blur/change
- [x] Identical button sizes (`width`, `height`, `padding`) for all action buttons
- [x] Separate Search window/modal for every form (not inline)
- [x] 1/4th A4 (`105mm × 148.5mm`) print layout for all PDFs & no "Kanak Traders" branding anywhere

### 3. Phase A: Updates to Existing Forms (Strict Order)
- [x] **Item Form**: Only `Item Name`, `Sale Rate`, `Opening Stock`, `Remark`; form on left, alphabetical Item List (`SNo.`, `Item Name`) on right; separate Search modal
- [x] **Party Form**: Only `Name`, `Address` (2 fields), `City`, `State`, `Mobile No.`, `Opening Balance`, `Remark`; form on left, alphabetical Party List (`SNo.`, `Party Name`) on right; separate Search modal
- [x] **Sale Form**: Auto-generated `Bill No.`, Top Left (`Party` searchable dropdown, `Address`, `City`, `State`, `Mob.`), Top Right (`Bill No.`, `Date`), Line Items (`S.No`, `Item`, `Qty.`, `Rate`, `Amount` + `+New Item`), Bottom Right stacked totals (`Sub Total`, `Adj.`, `Net Total`), identical-size buttons (`Save`, `Update`, `Delete`, `D.Challan`, `Rate Bill`, `Search`, `Clear`, `New`), 1/4th A4 `D.Challan` & `Rate Bill` PDFs with no "Kanak Traders" text

### 4. Phase B: New Forms (Strict Order)
- [x] **Sale Report** (`SaleReport`): Filterable by date range / party, view & 1/4th A4 print/PDF
- [x] **Purchase** (`Purchase`): Supplier party, auto-generated/editable bill no., line items, totals, CRUD, separate Search modal, 1/4th A4 print/PDF
- [x] **Purchase Report** (`PurchaseReport`): Filterable by date range / party, view & 1/4th A4 print/PDF
- [x] **Receipt Entry** (`ReceiptEntry`): Auto-generated voucher/receipt no., date, party, amount, mode/remark, CRUD, separate Search modal, 1/4th A4 print/PDF
- [x] **Payment Entry** (`PaymentEntry`): Auto-generated voucher/payment no., date, party, amount, mode/remark, CRUD, separate Search modal, 1/4th A4 print/PDF

### 5. Verification
- [x] Expand `tests/test_e2e.py` to cover all updated & new endpoints, CRUD flows, alphabetical lists, and 1/4th A4 PDF outputs
- [x] Run `.venv/bin/python -m pytest -v tests/test_e2e.py` and verify all tests pass

## 5. PythonAnywhere WSGI Migration (Flask)
- [x] Replace FastAPI/Uvicorn with Flask (`requirements.txt`, `app/main.py`) for native PythonAnywhere WSGI compatibility without `a2wsgi`
- [x] Convert all API routers (`items`, `parties`, `sales`, `purchases`, `receipts`, `payments`) to Flask Blueprints with shared Pydantic validation (`422` errors) and `flask.g` SQLAlchemy session lifecycle
- [x] Update `tests/test_e2e.py` to Flask `app.test_client()` and verify all 6 E2E tests pass

## Phase 3: Authentication, Ledgers & Grouped Navigation
### 1. Documentation
- [x] Update `Tasks.md` with Phase 3 tasks in real time
- [x] Update `Decisions.md` with authentication/session and ledger/stock calculation decisions

### 2. Login Page & Session Authentication
- [x] Implement Flask session-based authentication (`app.secret_key`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/me`) and protect all `/api/*` routes (except `/api/health` and `/api/auth/login`)
- [x] Create concise Login form (Username, Password, Login button) gating access to the app + Logout option in top bar

### 3. Party Statement & All Party Balance
- [x] Backend endpoints for Party Statement (`/api/reports/party-statement` & `/api/reports/party-statement/pdf`) and All Party Balance (`/api/reports/party-balances` & `/api/reports/party-balances/pdf`)
- [x] Frontend views for Party Statement (searchable Party dropdown, From/To Date, View, Print PDF) and All Party Balance (table + Print PDF)
- [x] 1/4th A4 PDF generation for Party Statement and All Party Balance (no "Kanak Traders" branding)

### 4. Item Statement & All Item Stock
- [x] Backend endpoints for Item Statement (`/api/reports/item-statement` & `/api/reports/item-statement/pdf`) and All Item Stock (`/api/reports/item-stock` & `/api/reports/item-stock/pdf`)
- [x] Frontend views for Item Statement (searchable Item dropdown, From/To Date, View, Print PDF) and All Item Stock (table + Print PDF)
- [x] 1/4th A4 PDF generation for Item Statement and All Item Stock (no "Kanak Traders" branding)

### 5. Grouped Dropdown Navigation
- [x] Reorganize top navigation bar into 4 dropdown menus: `Master ▾`, `Entry ▾`, `Report ▾`, `Account ▾`

### 6. Verification
- [x] Expand `tests/test_e2e.py` to test login/logout, Party Statement, All Party Balance, Item Statement, All Item Stock, and their 1/4th A4 PDFs
- [x] Run `.venv/bin/python -m pytest -v tests/test_e2e.py` and verify all tests pass


## Phase 4: Strict Validation, Remarks & Uniform Button Styling
### 1. Case-Insensitive Uniqueness & Strict Master Validation (Item & Party)
- [x] Item Master (`app/routers/items.py`): Enforce case-insensitive uniqueness on `item_name` on both `POST` and `PUT` (`409` `"Item '<name>' already exists"`)
- [x] Party Master (`app/routers/parties.py`): Enforce case-insensitive uniqueness on `party_name` on both `POST` and `PUT` (`409` `"Party '<name>' already exists"`)
- [x] Strict Sale & Purchase Validation (`app/static/app.js`, `app/routers/sales.py`, `app/routers/purchases.py`): Reject non-matching Party or Item with `"No item found like '<name>'"` / `"No party found like '<name>'"`

### 2. Remark Field in Sale, Purchase & Party Statement
- [x] Database & API (`app/models.py`, `app/db.py`, `app/schemas.py`, `app/routers/sales.py`, `app/routers/purchases.py`): Add `remark` (`String(255)`, nullable) to `Sale` and `Purchase`
- [x] UI (`app/static/index.html`, `app/static/app.js`): Add `#sale-remark` / `#pur-remark` above action buttons and update Enter-key flow (`Adj.` → `Remark` → `Save`)
- [x] Party Statement (`app/routers/reports.py`, `app/static/index.html`, `app/static/app.js`, `app/services/pdf_service.py`): Include `remark` in Party Statement transactions, UI table, and 1/4th A4 PDF

### 3. Uniform Greyish Button Styling
- [x] `app/static/styles.css`: Uniform greyish `.btn-action` styling (`background: #f8fafc`, `color: var(--text)`, `border: 1px solid var(--border)`) with clear `:hover`, `:focus`, and `:focus-visible` states

### 4. Verification
- [x] Expand `tests/test_e2e.py` for Phase 4 features and run `APP_PASSWORD=admin123 .venv/bin/python -m pytest -v tests/test_e2e.py`


## Phase 5: Sale Old Balance / Grand Total & Category Master
### 1. Sale Invoice: `Old Balance` & `Grand Total`
- [x] `app/static/index.html` (`#view-sale`): Add `#sale-old-balance` (below `Date`) and `#sale-grand-total` (below `Net Total`)
- [x] `app/static/app.js`: Fetch `/api/parties/${partyId}/balance` on party selection, update `recalcSaleTotals()` for `#sale-grand-total`, and clear both on `clearSaleForm()` / `newSaleForm()`

### 2. Category Master & Linking to Item Master
- [x] Database & Models (`app/models.py`, `app/db.py`): Add `Category` table and `Item.category_id` FK + `_ensure_columns` migration
- [x] Schemas & Routers (`app/schemas.py`, `app/routers/categories.py`, `app/routers/items.py`, `app/main.py`): Category CRUD (`/api/categories`) + `category_id` & `category_name` in Item schemas/routes
- [x] Frontend UI (`app/static/index.html`, `app/static/app.js`): Add `Category` under `Master ▾`, `#view-category`, and searchable Category dropdown in `#view-item`

### 3. Verification
- [x] Expand `tests/test_e2e.py` for Category CRUD, Item-Category linking, and Sale `Old Balance` / `Grand Total`
- [x] Run `APP_PASSWORD=admin123 .venv/bin/python -m pytest -v tests/test_e2e.py` and confirm all tests pass


## WhatsApp Rate Bill PDF Sending
- [x] Add `requests` to `requirements.txt` and install in `.venv`.
- [x] Implement `app/services/whatsapp_service.py` (`normalize_mobile`, `send_rate_bill_pdf` via Meta Cloud API v21.0 Media + Messages endpoints).
- [x] Add `POST /api/sales/<int:sale_id>/send-whatsapp` in `app/routers/sales.py` with `400`/`502` error handling.
- [x] Add `#sale-whatsapp` button in `#view-sale` and `Send Rate Bill on WhatsApp` checkbox in the Sale Print Checklist Modal (`app/static/index.html`, `app/static/app.js`).
- [x] Document Meta Developer Sandbox setup in `Decisions.md` and add e2e tests in `tests/test_e2e.py`.
