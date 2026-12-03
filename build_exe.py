"""Build script to package KanakTraders.exe into KanakTraders/ using PyInstaller."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "KanakTraders" / "KanakTraders.spec"
DIST = ROOT / "KanakTraders"


def main() -> None:
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--distpath",
        str(DIST),
        "--workpath",
        str(ROOT / "build"),
        str(SPEC),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print(f"Build complete. Output in: {DIST}")


if __name__ == "__main__":
    main()
