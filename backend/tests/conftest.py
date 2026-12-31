import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BACKEND), str(BACKEND / "tests")]
PORT = 5544
# Set before the app is imported, so tests can never touch a real database or key.
os.environ["DATABASE_URL"] = f"postgresql://postgres:postgres@127.0.0.1:{PORT}/postgres"
os.environ["GEMINI_FDE_TALENT_HUNT_KEY"] = ""
os.environ["ALUMNX_MCP_URL"] = ""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def database():
    process = subprocess.Popen([shutil.which("node"), "start.mjs"], cwd=BACKEND.parent / "devdb",
                               env={**os.environ, "DEVDB_PORT": str(PORT), "DEVDB_DIR": "memory://"})
    for _ in range(120):
        try:
            socket.create_connection(("127.0.0.1", PORT), 1).close()
            break
        except OSError:
            time.sleep(0.5)
    yield
    process.terminate()


@pytest.fixture(scope="session")
def client(database):
    import fakes
    from app import config, jobs, limits, llm, main
    llm.generate, llm.embed = fakes.generate, fakes.embed
    real_search = jobs.search
    jobs.search = lambda tool, text, count=10, server=None: real_search(tool, text, count, server or fakes.portal)
    main.per_minute = limits.SlidingWindow(1000, 60)
    main.per_day = limits.SlidingWindow(10_000, 60)
    with TestClient(main.app) as test_client:
        for _ in range(120):
            health = test_client.get("/api/health").json()
            if health["chunks"] and health["chunks"] == health["embedded"]:
                break
            time.sleep(0.25)
        yield test_client
