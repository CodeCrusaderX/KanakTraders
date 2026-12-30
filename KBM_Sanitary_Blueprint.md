# KBM Sanitary — Application Blueprint & Reference Specification

> **Purpose**: This document is the complete architectural, database, UI/UX, and print specification derived from **Kanak Traders**, serving as the exact blueprint to build **KBM_Sanitary** (a separate repository for sanitary items).

---

## 1. Architecture & Tech Stack

### 1.1 Backend
- **Framework**: **Flask** (`app/main.py`) — WSGI-native for both PythonAnywhere cloud hosting and local desktop execution.
- **ORM**: **SQLAlchemy** (`app/db.py`, `app/models.py`) using `DeclarativeBase` and `Mapped` / `mapped_column` typing.
- **Validation**: **Pydantic** (`app/schemas.py`) for request/response payload validation.
- **PDF Generation**: **fpdf2** (`app/services/pdf_service.py`) generating 1/4th A4 bills/receipts/payments and Full A4 reports into `Reports/`.
- **WhatsApp Integration**: **Meta WhatsApp Business Cloud API v21.0** (`app/services/whatsapp_service.py`) using `requests` to upload PDFs and send template messages (`sale_bill`, `purchase_bill`, `payment_receipt`, `payment_made`, `party_statement`).
- **Legacy Import**: `access_parser` (`app/services/import_service.py`) for importing `.mdb` (`TallyAcc.mdb`) data.

### 1.2 Frontend
- **Stack**: Vanilla **HTML5 / CSS3 / ES6+ JavaScript** (`app/static/index.html`, `app/static/styles.css`, `app/static/app.js`) served as a single-page application (SPA) from `/` (`send_file("index.html")`).
- **No build step required**: Static assets are served directly by Flask (`/static/...`) with cache-busting query params.

### 1.3 Database (Dual-Mode: MySQL + SQLite)
Configured in `app/db.py`:
1. **Environment override**: `KANAK_DB_URL` (e.g., `mysql+pymysql://...` or `sqlite:///...`).
2. **Config file**: `Database/db_config.json` (defaults to `mysql` on `127.0.0.1:3306`, `database: kanak_traders`, with `sqlite_fallback: true`).
3. **Fallback**: If MySQL is unreachable and `sqlite_fallback` is `true`, automatically falls back to `Database/kanak_traders.db` (`check_same_thread: False`).
4. **Lightweight Schema Evolution**: `_ensure_columns()` inspects existing tables on startup and runs `ALTER TABLE ... ADD COLUMN` for any missing columns.

### 1.4 Cloud & Desktop Deployment
- **Cloud (PythonAnywhere)**: WSGI points to `app.main:app` with MySQL or SQLite.
- **Desktop (`KanakTraders.exe`)**:
  - Built via **PyInstaller** (`KanakTraders/KanakTraders.spec` + `build_exe.py`, automated in `.github/workflows/build-windows.yml` on `windows-latest` with Python 3.12).
  - Bundles `app/static` into `_MEIPASS/app/static` and runs `console=False`.
  - **Auto-launch**: Opens `http://127.0.0.1:8765` in the default browser after 1.2s.
  - **Pendrive Watchdog**: When `sys.frozen` is `True`, a daemon thread (`_watch_drive`) checks `DB_DIR.exists()` every 2 seconds; if the pendrive/directory is unplugged/removed, it immediately exits via `os._exit(0)`.

---

## 2. Database Schema

All tables are defined in `app/models.py` (`Base.metadata.create_all`).

### 2.1 `categories`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `category_name` | `String(120)` | Unique, Not Null, Indexed |
| `remark` | `String(255)` | Not Null, default `""` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.2 `items`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `item_code` | `String(32)` | Unique, Not Null, Indexed |
| `item_name` | `String(150)` | Not Null, Indexed |
| `category_id` | `Integer` | FK → `categories.id`, Nullable, Indexed |
| `unit` | `String(32)` | Not Null, default `"PCS"` |
| `sale_rate` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `purchase_rate` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `opening_stock` | `Numeric(12, 3)` | Not Null, default `0.000` |
| `remark` | `String(255)` | Not Null, default `""` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.3 `parties`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `party_code` | `String(32)` | Unique, Not Null, Indexed |
| `party_name` | `String(150)` | Not Null, Indexed |
| `address` | `String(255)` | Not Null, default `""` |
| `address2` | `String(255)` | Not Null, default `""` |
| `city` | `String(120)` | Not Null, default `""` |
| `state` | `String(120)` | Not Null, default `""` |
| `city_state` | `String(120)` | Not Null, default `""` |
| `mobile` | `String(20)` | Not Null, default `""` |
| `gstin` | `String(20)` | Not Null, default `""` |
| `opening_debit` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `opening_credit` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `opening_balance` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `party_type` | `String(32)` | Not Null, default `"Customer"` |
| `remark` | `String(255)` | Not Null, default `""` |
| `whatsapp_opt_in` | `Boolean` | Not Null, default `True` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.4 `sales`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `bill_no` | `String(32)` | Unique, Not Null, Indexed |
| `bill_date` | `Date` | Not Null, Indexed |
| `party_id` | `Integer` | FK → `parties.id` (`ondelete="RESTRICT"`), Not Null |
| `party_name` | `String(150)` | Not Null |
| `party_address` | `String(255)` | Not Null, default `""` |
| `party_city` | `String(120)` | Not Null, default `""` |
| `party_state` | `String(120)` | Not Null, default `""` |
| `party_mobile` | `String(20)` | Not Null, default `""` |
| `party_gstin` | `String(20)` | Not Null, default `""` |
| `payment_mode` | `String(32)` | Not Null, default `"Cash"` |
| `remarks` | `String(255)` | Not Null, default `""` |
| `remark` | `String(255)` | Nullable, default `""` |
| `total_qty` | `Numeric(12, 3)` | Not Null, default `0.000` |
| `sub_total` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `adj_amount` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `discount_amount` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `other_charges` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `net_total` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.5 `sale_items`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `sale_id` | `Integer` | FK → `sales.id` (`ondelete="CASCADE"`), Not Null |
| `s_no` | `Integer` | Not Null |
| `item_id` | `Integer` | FK → `items.id` (`ondelete="RESTRICT"`), Not Null |
| `item_name` | `String(150)` | Not Null |
| `unit` | `String(32)` | Not Null, default `"PCS"` |
| `qty` | `Numeric(12, 3)` | Not Null, default `0.000` |
| `rate` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `amount` | `Numeric(14, 2)` | Not Null, default `0.00` |

### 2.6 `purchases`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `bill_no` | `String(32)` | Unique, Not Null, Indexed |
| `bill_date` | `Date` | Not Null, Indexed |
| `party_id` | `Integer` | FK → `parties.id` (`ondelete="RESTRICT"`), Not Null |
| `party_name` | `String(150)` | Not Null |
| `party_address` | `String(255)` | Not Null, default `""` |
| `party_city` | `String(120)` | Not Null, default `""` |
| `party_state` | `String(120)` | Not Null, default `""` |
| `party_mobile` | `String(20)` | Not Null, default `""` |
| `remarks` | `String(255)` | Not Null, default `""` |
| `remark` | `String(255)` | Nullable, default `""` |
| `total_qty` | `Numeric(12, 3)` | Not Null, default `0.000` |
| `sub_total` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `adj_amount` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `net_total` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.7 `purchase_items`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `purchase_id` | `Integer` | FK → `purchases.id` (`ondelete="CASCADE"`), Not Null |
| `s_no` | `Integer` | Not Null |
| `item_id` | `Integer` | FK → `items.id` (`ondelete="RESTRICT"`), Not Null |
| `item_name` | `String(150)` | Not Null |
| `qty` | `Numeric(12, 3)` | Not Null, default `0.000` |
| `rate` | `Numeric(12, 2)` | Not Null, default `0.00` |
| `amount` | `Numeric(14, 2)` | Not Null, default `0.00` |

### 2.8 `receipts`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `receipt_no` | `String(32)` | Unique, Not Null, Indexed |
| `receipt_date` | `Date` | Not Null, Indexed |
| `party_id` | `Integer` | FK → `parties.id` (`ondelete="RESTRICT"`), Not Null |
| `party_name` | `String(150)` | Not Null |
| `amount` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `payment_mode` | `String(32)` | Not Null, default `"Cash"` |
| `remark` | `String(255)` | Not Null, default `""` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.9 `payments`
| Column | Type | Constraints / Default |
|---|---|---|
| `id` | `Integer` | PK, autoincrement |
| `payment_no` | `String(32)` | Unique, Not Null, Indexed |
| `payment_date` | `Date` | Not Null, Indexed |
| `party_id` | `Integer` | FK → `parties.id` (`ondelete="RESTRICT"`), Not Null |
| `party_name` | `String(150)` | Not Null |
| `amount` | `Numeric(14, 2)` | Not Null, default `0.00` |
| `payment_mode` | `String(32)` | Not Null, default `"Cash"` |
| `remark` | `String(255)` | Not Null, default `""` |
| `created_at` | `DateTime` | `server_default=func.now()` |
| `updated_at` | `DateTime` | `server_default=func.now()`, `onupdate=func.now()` |

### 2.10 `app_settings`
| Column | Type | Constraints / Default |
|---|---|---|
| `key` | `String(64)` | PK |
| `value` | `String(255)` | Not Null (e.g., `app_password`, default `"12345678"`) |

---

## 3. Authentication & Security

- **Password-Only Login**:
  - `POST /api/auth/login` accepts `{ password }` (username defaults to `APP_USERNAME` env var `"admin"`).
  - Uses `hmac.compare_digest` against `app_settings["app_password"]` (or `APP_PASSWORD` env var `"12345678"`).
  - `session.permanent = False`.
- **Session Clearing on Load/Refresh**:
  - `checkAuthOnLoad()` in `app.js` calls `POST /api/auth/logout` on every page load/refresh and displays `#login-screen`, ensuring the user must re-authenticate after any refresh.
- **API Gate**:
  - `@app.before_request` blocks all `/api/*` routes (returning `401`) unless `session.get("user")` is set, except `/api/health`, `/api/auth/login`, and `/api/whatsapp/webhook`.
- **Change Password Modal**:
  - Accessible via `Account ▾` → `Change Password` (`POST /api/auth/change-password`). Requires `current_password`, `new_password`, and `confirm_password`.
- **Developer-Protected `Import Old Data`**:
  - Accessible via `Account ▾` → `Import Old Data` (`POST /api/auth/import-mdb`).
  - Requires `DEVELOPER_IMPORT_PASSWORD` (`#Jee2022`). Incorrect password returns `403` with `"Contact Raj Consultancy Services for accessing this feature"`.

---

## 4. Pages, Fields, Buttons, Layout & Color Themes

### 4.1 Top Navigation & Global UI
- **Topbar**: Brand title on left; 4 dropdown menus on right:
  - `Master ▾`: `Category`, `Item`, `Party`
  - `Entry ▾`: `Sale`, `Purchase`, `Receipt Entry`, `Payment Entry`
  - `Report ▾`: `Sale Report`, `Sale Detail`, `Purchase Report`, `Purchase Detail`, `Party Statement`, `All Party Balance`, `Party by City`, `Item Statement`, `All Item Stock`, `WhatsApp Inbox`
  - `Account ▾`: `User: admin`, `Change Password`, `Import Old Data`, `Logout`
- **Default Landing Page**: `Sale` (`#view-sale`).
- **Uniform Greyish Buttons**: `.btn-action` (`82px × 34px`, `#f8fafc` background, `1px solid var(--border)`, hover `#e2e8f0`).
- **Centered Toast Notifications**: `.toast` (`position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%)`, dark `#0f172a` background, white text, `z-index: 3000`).

### 4.2 Per-Page Color Themes (`2px solid` borders)
| View | Background | Border / Accent | Title Color | Input Background |
|---|---|---|---|---|
| **Category** (`#view-category`) | `#e0e7ff` | `#4f46e5` | `#312e81` | `#eef2ff` |
| **Item** (`#view-item`) | `#e0f2fe` | `#0284c7` | `#0c4a6e` | `#f0f9ff` |
| **Party** (`#view-party`) | `#ccfbf1` | `#0d9488` | `#134e4a` | `#f0fdfa` |
| **Sale** (`#view-sale`) | `#fce7f3` | `#db2777` | `#831843` | `#fff1f8` |
| **Purchase** (`#view-purchase`) | `#ede9fe` | `#7c3aed` | `#4c1d95` | `#f5f3ff` |
| **Receipt** (`#view-receipt`) | `#dcfce7` | `#16a34a` | `#14532d` | `#f0fdf4` |
| **Payment** (`#view-payment`) | `#fef3c7` | `#d97706` | `#78350f` | `#fffbeb` |
| **Sale Report & Detail** | `#ffe4e6` | `#e11d48` | `#881337` | — |
| **Purchase Report & Detail** | `#f3e8ff` | `#9333ea` | `#581c87` | — |
| **Party Statement & All Party Balance** | `#cffafe` | `#0891b2` | `#164e63` | — |
| **Item Statement & All Item Stock** | `#e2e8f0` | `#475569` | `#1e293b` | — |
| **Party by City** (`#view-party-city`) | `#e0e7ff` | `#4338ca` | `#312e81` | `#eef2ff` |

### 4.3 Master Views
1. **Category**:
   - Fields: `Category Name` (required, unique), `Remark`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Clear`.
   - Right pane: Table (`SNo.`, `Category Name`).
2. **Item**:
   - Fields: `Item Code`, `Item Name` (required), `Category` (autocomplete/select), `Unit` (default `PCS`), `Sale Rate`, `Purchase Rate`, `Opening Stock`, `Remark`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Clear`.
   - Right pane: Table (`Item Code`, `Item Name`, `Sale Rate`, `Purchase Rate`, `Stock`).
3. **Party**:
   - Fields: `Party Code`, `Party Name` (required), `Address`, `Address 2`, `City`, `State`, `Mobile`, `GSTIN`, `Opening Debit`, `Opening Credit`, `Party Type` (`Customer`/`Supplier`), `Remark`, `WhatsApp Opt-In`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Clear`.
   - Right pane: Table (`Party Code`, `Party Name`, `City`, `Mobile`).

### 4.4 Entry Views
1. **Sale**:
   - Header: `Bill No`, `Bill Date` (sticky working date), `Party` (autocomplete), `Address`, `City`, `Mobile`, `Payment Mode` (`Cash`/`Credit`), `Remark`.
   - Line Items Grid: `S.No`, `Item` (autocomplete), `Qty`, `Rate`, `Amount` (auto-calculated `Qty × Rate`).
   - Footer Totals: `Total Qty`, `Sub Total`, `Adj. Amount`, `Net Total`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Print` (opens Print Checklist modal: Delivery Challan / Rate Bill), `Clear`, `WhatsApp` (sends Rate Bill PDF).
2. **Purchase**:
   - Same structure as Sale, using `Purchase Rate` defaults and `Purchase` numbering.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Print`, `Clear`.
3. **Receipt Entry**:
   - Fields: `Receipt No`, `Date`, `Party` (autocomplete), `Amount`, `Payment Mode`, `Remark`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Print`, `Clear`.
4. **Payment Entry**:
   - Fields: `Payment No`, `Date`, `Party` (autocomplete), `Amount`, `Payment Mode`, `Remark`.
   - Buttons: `Save`, `New`, `Update`, `Delete`, `Search`, `Print`, `Clear`.

### 4.5 Report Views
1. **Sale Report**: Filter by `From Date`, `To Date`, `Party`. Shows bill list with clickable `Bill No` (`.bill-link`) to jump to Sale entry, plus `Print` (Full A4).
2. **Purchase Report**: Filter by `From Date`, `To Date`, `Party`. Clickable `Bill No` to jump to Purchase entry, plus `Print`.
3. **Sale Detail**: Item-wise sale breakdown with `From Date`, `To Date`, `Party`, `Item`, `Category` filters, `tfoot` totals, and `Print`.
4. **Purchase Detail**: Item-wise purchase breakdown with filters, `tfoot` totals, and `Print`.
5. **Party Statement**: Filter by `Party`, `From Date`, `To Date`. Shows Opening Balance, chronological ledger (Sales, Purchases, Receipts, Payments), Running Balance, Closing Balance, `Print` (Full A4), and `WhatsApp` send.
6. **All Party Balance**: Filter by `As On Date`, `Party Type`. Shows all parties with Debit/Credit/Net Balance and `Print`.
7. **Item Statement**: Filter by `Item`, `From Date`, `To Date`. Shows Opening Stock, Inward (Purchases), Outward (Sales), Closing Stock, and `Print`.
8. **All Item Stock**: Filter by `As On Date`, `Category`. Shows Category-grouped stock with `.cat-subtotal-row` and `.grand-total-row`, plus `Print`.
9. **Party by City**: Filter by `City` input. Lists matching parties with address/mobile/balance and `Print`.

---

## 5. UX, Keyboard & Validation Rules

- **Blank Defaults**: Numeric/text fields start blank rather than pre-filled with `0` where appropriate; `100` → `100.00` formatting on blur.
- **Select-All on Focus**: Focusing numeric/text inputs selects all text for fast overwrite.
- **Auto-Focus First Field**: Switching views automatically focuses the first input field.
- **Sticky Working Date**: Entry forms remember the last used `Bill Date` / `Date` across `New`/`Save` cycles within the session.
- **Single-`Enter` Autocomplete & Field-to-Field Flow**: Pressing `Enter` selects the highlighted autocomplete item and advances focus to the next field.
- **Modal Arrow Navigation**:
  - `Add Item` modal (`Yes`/`No`): `ArrowLeft` / `ArrowRight` toggles focus between `#add-item-yes` and `#add-item-no`.
  - `Print Checklist` modal (`OK`/`Cancel`): `ArrowLeft` / `ArrowRight` toggles focus between `#print-checklist-ok` and `#print-checklist-cancel`.
  - `Search` modal: `ArrowUp` / `ArrowDown` moves row selection, `Enter` loads the selected record.
- **Single-Click `Clear`**: `mousedown` `e.preventDefault()` on `*-clear` buttons prevents blur/change race conditions so `Clear` always works on the very first click.
- **Confirm-Delete Dialogs**: All `Delete` actions prompt for confirmation before calling `DELETE /api/...`.
- **Case-Insensitive Uniqueness & Strict Master Validation**: Master names/codes (Category, Item, Party) are validated case-insensitively on the backend; transactions require valid existing `party_id` and `item_id` (`RESTRICT` foreign keys).

---

## 6. PDF Print Specifications

### 6.1 1/4th A4 Bills, Receipts & Payments (`app/services/pdf_service.py`)
Designed for **Canon LBP2900** (centered 105mm × 147mm sheet on A4):
- **Page**: `FPDF(orientation="P", unit="mm", format="A4")` (`210mm × 297mm`).
- **Margins**:
  - `QUAD_WIDTH = 105.0 mm`, `QUAD_HEIGHT = 147.0 mm`, `MARGIN = 8.0 mm`.
  - `LEFT_MARGIN = (210 - 105)/2 + 8 = 60.5 mm`.
  - `RIGHT_MARGIN = 60.5 mm`.
  - `BOTTOM_MARGIN = 297 - 147 + 8 = 158.0 mm` (auto page break at `y = 139mm`).
  - `USABLE_W = 89.0 mm` (`x: 60.5mm .. 149.5mm`).
- **Fonts**: `Helvetica` (`B` 10pt for title, `B` 7.5pt for headers/totals, regular 7.5pt for rows, 7pt for signatures).
- **Modes**:
  - **Delivery Challan**: Columns `S.No` (10mm), `Item` (59mm), `Qty.` (20mm) — no rates/amounts; shows `Total Qty`.
  - **Rate Bill / Estimate**: Columns `S.No` (9mm), `Item` (34mm), `Qty.` (14mm), `Rate` (15mm), `Amount` (17mm); shows `Sub Total`, `Adj.`, `Net Total`, `Old Balance`, `Grand Total`.
- **WhatsApp Rate Bill PDF**: Generates the `Rate_Bill_<bill_no>.pdf` and uploads it to Meta Graph API (`/{phone_id}/media`), then sends the `sale_bill` template with `{{1}}` Party Name, `{{2}}` Bill No, `{{3}}` Net Total.

### 6.2 Full A4 Reports
- **Page**: `FPDF(orientation="P", unit="mm", format="A4")` (`210mm × 297mm`).
- **Margins**: `10.0 mm` on all sides (`set_auto_page_break(auto=True, margin=10.0)`).
- Used for Sale Report, Purchase Report, Sale/Purchase Detail, Party Statement, All Party Balance, Item Statement, All Item Stock, and Party by City.
