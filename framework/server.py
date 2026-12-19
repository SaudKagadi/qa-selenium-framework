"""Start and stop a private copy of the QA Shop for the tests."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import requests

ROOT = Path(__file__).resolve().parents[1]
STARTUP_TIMEOUT_SECONDS = 30

# a session that ignores proxy settings on the machine, so local checks stay local
_http = requests.Session()
_http.trust_env = False


@dataclass(frozen=True)
class ServerInfo:
    base_url: str
    db_path: Path


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_until_healthy(base_url: str, proc: subprocess.Popen, log_path: Path) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(
                f"API process exited with code {proc.returncode} during startup:\n"
                f"{log_path.read_text(errors='replace')[-2000:]}"
            )
        try:
            if _http.get(f"{base_url}/health", timeout=1).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.1)
    raise RuntimeError(
        f"API did not become healthy within {STARTUP_TIMEOUT_SECONDS}s:\n"
        f"{log_path.read_text(errors='replace')[-2000:]}"
    )


@contextmanager
def running_api(workdir: Path) -> Iterator[ServerInfo]:
    """Run the API on a free port with a new SQLite file inside workdir."""
    workdir.mkdir(parents=True, exist_ok=True)
    db_path = workdir / "shop.db"
    log_path = workdir / "server.log"
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "DB_PATH": str(db_path)}
    with open(log_path, "wb") as log:
        proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning",
            ],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_until_healthy(base_url, proc, log_path)
            yield ServerInfo(base_url, db_path)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
