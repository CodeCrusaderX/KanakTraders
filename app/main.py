"""FastAPI entry point and dual-mode (Desktop PyWebView / Browser Server) launcher."""

from __future__ import annotations

import os
import sys
import threading
import time
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.db import init_tables
from app.routers import items, parties, payments, purchases, receipts, sales

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    STATIC_DIR = Path(sys._MEIPASS) / "app" / "static"  # type: ignore[attr-defined]
else:
    STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_tables()
    yield


app = FastAPI(title="Kanak Traders", version="1.0.0", lifespan=lifespan)
app.include_router(items.router)
app.include_router(parties.router)
app.include_router(sales.router)
app.include_router(purchases.router)
app.include_router(receipts.router)
app.include_router(payments.router)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/api/health")
def health_check() -> dict:
    return {"status": "ok", "app": "Kanak Traders"}


@app.get("/")
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


def run_desktop() -> None:
    """Launch FastAPI in a background thread and open PyWebView (or default browser)."""
    host = "127.0.0.1"
    port = int(os.environ.get("KANAK_PORT", "8765"))
    url = f"http://{host}:{port}"

    server_thread = threading.Thread(
        target=uvicorn.run,
        args=(app,),
        kwargs={"host": host, "port": port, "log_level": "warning"},
        daemon=True,
    )
    server_thread.start()
    time.sleep(0.8)

    try:
        import webview  # type: ignore

        webview.create_window("Kanak Traders — Business Management", url, width=1280, height=820)
        webview.start()
    except Exception:
        webbrowser.open(url)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    run_desktop()
