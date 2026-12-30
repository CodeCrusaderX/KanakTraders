"""Flask entry point for Kanak Traders (WSGI-native for PythonAnywhere & local dev)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from flask import Flask, g, jsonify, request, send_file, send_from_directory, session

from app.db import REPORTS_DIR, init_tables
from app.routers import auth, categories, items, parties, payments, purchases, receipts, reports, sales, whatsapp
from app.routers._helpers import ApiError

if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    STATIC_DIR = Path(sys._MEIPASS) / "app" / "static"  # type: ignore[attr-defined]
else:
    STATIC_DIR = Path(__file__).resolve().parent / "static"


app = Flask(
    __name__,
    static_folder=str(STATIC_DIR),
    static_url_path="/static",
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "kanak-traders-dev-secret-key-change-in-prod")

init_tables()

app.register_blueprint(auth.bp)
app.register_blueprint(categories.bp)
app.register_blueprint(items.bp)
app.register_blueprint(parties.bp)
app.register_blueprint(sales.bp)
app.register_blueprint(purchases.bp)
app.register_blueprint(receipts.bp)
app.register_blueprint(payments.bp)
app.register_blueprint(reports.bp)
app.register_blueprint(whatsapp.bp)


@app.before_request
def require_auth():
    if request.path.startswith("/api/") and request.path not in ("/api/health", "/api/auth/login", "/api/whatsapp/webhook"):
        if not session.get("user"):
            return jsonify({"detail": "Authentication required"}), 401


@app.teardown_appcontext
def close_db_session(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.errorhandler(ApiError)
def handle_api_error(err: ApiError):
    return jsonify({"detail": err.detail}), err.status_code


@app.get("/api/health")
def health_check():
    return jsonify({"status": "ok", "app": "Kanak Traders"})


@app.get("/")
def serve_index():
    return send_file(str(STATIC_DIR / "index.html"))


@app.get("/api/reports/<path:filename>")
def serve_report(filename: str):
    return send_from_directory(str(REPORTS_DIR), filename, mimetype="application/pdf")


if __name__ == "__main__":
    import sys
    import threading
    import time
    import webbrowser
    from app.db import DB_DIR

    if getattr(sys, "frozen", False):
        def _watch_drive():
            while True:
                time.sleep(2)
                if not DB_DIR.exists():
                    os._exit(0)

        threading.Thread(target=_watch_drive, daemon=True).start()

    host = os.environ.get("KANAK_HOST", "127.0.0.1")
    port = int(os.environ.get("KANAK_PORT", "8765"))
    threading.Timer(1.2, lambda: webbrowser.open(f"http://{host}:{port}")).start()
    app.run(host=host, port=port, debug=False)
