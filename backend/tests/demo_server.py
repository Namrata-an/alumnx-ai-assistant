"""Runs the whole app with the fake Gemini and fake portal, to work on the screens for free.

Usage, with devdb running:  python backend/tests/demo_server.py
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
os.environ["DATABASE_URL"] = os.environ.get("DEMO_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5533/postgres")
os.environ["ALUMNX_MCP_URL"] = ""
os.environ["GEMINI_FDE_TALENT_HUNT_KEY"] = ""

import fakes
import uvicorn
from app import jobs, llm, main

llm.generate, llm.embed = fakes.generate, fakes.embed
real_search = jobs.search
jobs.search = lambda tool, text, count=10: real_search(tool, text, count, fakes.portal)
uvicorn.run(main.app, host="127.0.0.1", port=8010)
