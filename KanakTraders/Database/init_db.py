"""Initialize the Kanak Traders database tables."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.db import engine, init_tables  # noqa: E402


def main() -> None:
    init_tables()
    print(f"Database initialized successfully using: {engine.url}")


if __name__ == "__main__":
    main()
