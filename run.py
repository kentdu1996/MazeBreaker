#!/usr/bin/env python3
"""MazeBreaker v3 — one-command launcher.

Starts the FastAPI backend (uvicorn) on :8000 and the Vite dev server on :5173,
streams both logs, and shuts everything down on Ctrl-C.

Usage:
    python3.11 run.py            # start backend + frontend (dev)
    python3.11 run.py --backend  # backend only
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")
VENV_PY = os.path.join(ROOT, ".venv", "bin", "python")


def _python() -> str:
    return VENV_PY if os.path.exists(VENV_PY) else sys.executable


def start_backend() -> subprocess.Popen:
    print("→ starting backend on http://127.0.0.1:8000 …")
    return subprocess.Popen(
        [_python(), "-m", "uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=BACKEND,
    )


def start_frontend() -> subprocess.Popen:
    print("→ starting frontend on http://127.0.0.1:5173 …")
    if not os.path.exists(os.path.join(FRONTEND, "node_modules")):
        print("  installing frontend deps (first run) …")
        subprocess.run(["npm", "install"], cwd=FRONTEND, check=True)
    return subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND)


def main() -> None:
    backend_only = "--backend" in sys.argv
    procs: list[subprocess.Popen] = [start_backend()]
    time.sleep(1.5)
    if not backend_only:
        procs.append(start_frontend())

    print("\nMazeBreaker is running. Open http://127.0.0.1:5173  (Ctrl-C to stop)\n")

    def shutdown(*_: object) -> None:
        print("\n← shutting down …")
        for p in procs:
            try:
                p.terminate()
            except ProcessLookupError:
                pass
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    for p in procs:
        p.wait()


if __name__ == "__main__":
    main()
