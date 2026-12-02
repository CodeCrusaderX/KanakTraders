# Kanak Traders — Architectural & Technical Decisions

## 1. Tech Stack & Dual-Mode Rendering
- **Decision**: **FastAPI + HTML/CSS/JS Web UI + PyWebView (Desktop `.exe`) / Browser (Server Mode)**.
- **Alternatives Considered**:
  - *Tkinter / CustomTkinter*: Native Python desktop GUI, but dated look-and-feel, no browser/server deployment capability, and cumbersome grid/searchable-dropdown widgets.
  - *PySide6 / PyQt6*: Rich desktop widgets, but heavy binary size, LGPL/commercial licensing considerations, and desktop-only (cannot serve over a network/browser).
- **Rationale**: Using FastAPI with a clean single-page web UI allows the exact same backend and frontend to run:
  1. As a standalone desktop `.exe` via `pywebview` (or local browser fallback) for single-PC use.
  2. As a network/server application (`uvicorn app.main:app`) accessible from any browser on the LAN without changing a single line of UI or business logic.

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
