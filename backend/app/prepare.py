"""Runs once while Vercel builds the app: creates the tables and indexes the Knowledge Base."""
import sys

from . import config, db, knowledge

if __name__ == "__main__":
    missing = [name for name, value in {"GEMINI_FDE_TALENT_HUNT_KEY": config.GEMINI_KEY, "ALUMNX_MCP_URL": config.MCP_URL}.items() if not value]
    if missing or "127.0.0.1" in config.DATABASE_URL:
        sys.exit(f"Set these environment variables in Vercel first: {', '.join(missing) or 'DATABASE_URL'}")
    db.start()
    chunks, embedded = knowledge.sync()
    db.pool.close()
    print(f"Knowledge Base ready: {chunks} passages, {embedded} newly indexed.")
