"""Local launcher for Shorts Factory (starts FastAPI backend and Vite frontend)."""
import subprocess
import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"


def main():
    print("Starting Shorts Factory (local-first studio)...")
    print("  Backend API: http://127.0.0.1:8000 (docs: /docs)")
    print("  Frontend UI: http://localhost:5173")

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload"],
        cwd=str(BACKEND_DIR),
    )

    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    frontend_proc = subprocess.Popen(
        [npm_cmd, "run", "dev"],
        cwd=str(FRONTEND_DIR),
    )

    try:
        backend_proc.wait()
        frontend_proc.wait()
    except KeyboardInterrupt:
        print("\nShutting down Shorts Factory...")
        backend_proc.terminate()
        frontend_proc.terminate()


if __name__ == "__main__":
    main()
