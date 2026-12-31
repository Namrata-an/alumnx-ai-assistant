"""The web API. It also serves the built React app."""
import logging
import re
import threading
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Path, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from . import agent, config, dashboard, db, insights, knowledge, llm, resume
from .limits import SlidingWindow

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)   # these log full URLs,
logging.getLogger("httpx2").setLevel(logging.WARNING)  # and the MCP link is private
log = logging.getLogger("app")


def _load_knowledge_base():
    try:
        knowledge.sync()
    except Exception as error:
        log.warning("Knowledge Base is not fully indexed (%s). Keyword search still works.", type(error).__name__)


@asynccontextmanager
async def lifespan(_):
    # On Vercel the build has already done this (see prepare.py), so the app starts faster.
    if not config.ON_VERCEL:
        db.start()
        threading.Thread(target=_load_knowledge_base, daemon=True).start()
    yield
    db.pool.close()


app = FastAPI(title="Alumnx AI Assistant", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

# The browser makes a random ID once and keeps it. It works like a login: chats
# can be opened only with the ID that created them.
Visitor = Annotated[UUID, Header(alias="X-Visitor-Id")]

per_minute = SlidingWindow(config.MESSAGES_PER_MINUTE, 60)
per_day = SlidingWindow(config.MESSAGES_PER_DAY, 24 * 60 * 60)


def limit_messages(request: Request):
    # The host's proxy adds the real address as the last entry.
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    address = forwarded or (request.client.host if request.client else "unknown")
    if per_minute.wait_time(address):
        raise HTTPException(429, "You are sending messages very fast. Please wait a minute.")
    if per_day.wait_time(address):
        raise HTTPException(429, "You have reached today's message limit. Please come back tomorrow.")


@app.exception_handler(llm.AssistantUnavailable)
def assistant_unavailable(_, error):
    return JSONResponse({"detail": str(error)}, 503)


@app.exception_handler(resume.ResumeError)
def resume_error(_, error):
    return JSONResponse({"detail": str(error)}, 400)


MESSAGE_SQL = """SELECT id, role, content, jobs, created_at
                 FROM messages WHERE conversation_id = %s AND id > %s ORDER BY id"""


def without_source(text):
    """Replies are saved with their Source line, for checking. Visitors get only the answer."""
    return re.sub(r"(?im)^\W*sources?\W*:.*$", "", text).strip()


def _messages(conversation_id, after=0):
    messages = db.rows(MESSAGE_SQL, (conversation_id, after))
    for message in messages:
        if message["role"] == "assistant":
            message["content"] = without_source(message["content"])
    return messages


def _own_conversation(conversation_id, visitor):
    found = db.one("SELECT id, title, feedback FROM conversations WHERE id = %s AND visitor_id = %s", (conversation_id, visitor))
    if not found:
        raise HTTPException(404, "This chat was not found.")
    return found


def _new_conversation(visitor, title):
    return db.one("INSERT INTO conversations (visitor_id, title) VALUES (%s, %s) RETURNING id, title, feedback", (visitor, title))


def _answer(conversation, shown_text, agent_text):
    """Run the agent, then save the question, the reply and the token usage together."""
    answer, turn = agent.reply(conversation["id"], agent_text)
    with db.transaction() as conn:
        question = conn.execute(
            "INSERT INTO messages (conversation_id, role, content) VALUES (%s, 'user', %s) RETURNING id",
            (conversation["id"], shown_text)).fetchone()
        saved = conn.execute(
            "INSERT INTO messages (conversation_id, role, content, jobs) VALUES (%s, 'assistant', %s, %s) RETURNING id",
            (conversation["id"], answer, Jsonb(turn.jobs))).fetchone()
        knowledge.save_usage(turn.usage, conversation["id"], saved["id"], conn)
        conn.execute("UPDATE conversations SET updated_at = now() WHERE id = %s", (conversation["id"],))
    return {"conversation": conversation,
            "messages": _messages(conversation["id"], question["id"] - 1)}


class ChatRequest(BaseModel):
    text: str
    conversation_id: UUID | None = None


@app.post("/api/chat", dependencies=[Depends(limit_messages)])
def chat(body: ChatRequest, visitor: Visitor):
    text = body.text.strip()
    if not text:
        raise HTTPException(400, "Please type a message.")
    if len(text) > config.MAX_MESSAGE_CHARS:
        raise HTTPException(400, f"Please keep messages under {config.MAX_MESSAGE_CHARS} characters.")
    if body.conversation_id:
        return _answer(_own_conversation(body.conversation_id, visitor), text, text)
    conversation = _new_conversation(visitor, text[:60])
    return _answer_or_remove(conversation, text, text)


def _answer_or_remove(conversation, shown_text, agent_text):
    """Do not leave an empty chat behind when the first reply fails."""
    try:
        return _answer(conversation, shown_text, agent_text)
    except Exception:
        db.run("DELETE FROM conversations WHERE id = %s", (conversation["id"],))
        raise


@app.post("/api/resume", dependencies=[Depends(limit_messages)])
def upload_resume(visitor: Visitor,
                  file: Annotated[UploadFile | None, File()] = None, text: Annotated[str, Form()] = "",
                  conversation_id: Annotated[UUID | None, Form()] = None):
    """Takes a PDF or Word file, or the text that the browser read from a photo."""
    if file:
        text = resume.extract_text(file.file.read(config.MAX_RESUME_BYTES + 1))
    else:
        text = resume.check_text(text[:50_000])
    clean_text = resume.remove_personal_details(text)
    existing = _own_conversation(conversation_id, visitor) if conversation_id else None
    conversation = existing or _new_conversation(visitor, "Jobs for my resume")
    saved = db.one("INSERT INTO resumes (conversation_id, clean_text) VALUES (%s, %s) RETURNING id",
                   (conversation["id"], clean_text))
    # The file name often holds the person's name, so it is not stored.
    shown = "Here's my resume. Please find jobs that fit me."
    answer = _answer if existing else _answer_or_remove
    return answer(conversation, shown, f"{shown}\n[file_id: {saved['id']}]")


@app.get("/api/conversations")
def list_conversations(visitor: Visitor):
    chats = db.rows("""
        SELECT c.id, c.title, c.updated_at,
               (SELECT content FROM messages WHERE conversation_id = c.id ORDER BY id DESC LIMIT 1) AS last_message
        FROM conversations c WHERE visitor_id = %s ORDER BY updated_at DESC LIMIT 100""", (visitor,))
    for chat in chats:
        chat["last_message"] = without_source(chat["last_message"] or "")
    return chats


@app.get("/api/conversations/{conversation_id}")
def open_conversation(conversation_id: UUID, visitor: Visitor):
    conversation = _own_conversation(conversation_id, visitor)
    return {"conversation": conversation, "messages": _messages(conversation_id)}


@app.delete("/api/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, visitor: Visitor):
    """Deletes the messages and the resume text too. Anonymous token counts are kept."""
    _own_conversation(conversation_id, visitor)
    db.run("DELETE FROM conversations WHERE id = %s", (conversation_id,))


@app.post("/api/conversations/{conversation_id}/label", status_code=204)
def label_last_reply(conversation_id: UUID, visitor: Visitor):
    """The browser asks for this after showing a reply, so the user never waits for it."""
    _own_conversation(conversation_id, visitor)
    last = db.one("""SELECT id, category FROM messages WHERE conversation_id = %s AND role = 'assistant'
                     ORDER BY id DESC LIMIT 1""", (conversation_id,))
    if last and last["category"] is None:
        insights.label(conversation_id, last["id"])


class Feedback(BaseModel):
    value: Literal["happy", "neutral", "not_happy"]
    comment: Annotated[str, Field(max_length=500)] = ""


@app.put("/api/conversations/{conversation_id}/feedback", status_code=204)
def give_feedback(conversation_id: UUID, body: Feedback, visitor: Visitor):
    _own_conversation(conversation_id, visitor)
    db.run("UPDATE conversations SET feedback = %s, feedback_comment = %s WHERE id = %s",
           (body.value, body.comment.strip(), conversation_id))


@app.get("/api/dashboard")
def get_dashboard(days: Annotated[int, Query(ge=1, le=365)] = 7):
    return dashboard.load(days)


@app.get("/api/dashboard/conversations/{short_id}")
def get_conversation_costs(short_id: Annotated[str, Path(pattern="^[0-9a-f]{8}$")]):
    return dashboard.load_conversation(short_id)


@app.get("/api/health")
def health():
    count = db.one("SELECT count(*) AS total, count(embedding) AS embedded FROM chunks")
    return {"ok": True, "chunks": count["total"], "embedded": count["embedded"],
            "gemini_key_set": bool(config.GEMINI_KEY), "jobs_link_set": bool(config.MCP_URL)}


if config.FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIR / "assets"), name="assets")

    @app.get("/{path:path}")
    def frontend(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        # no-cache: browsers check for a newer page every time, so users never see an old version.
        return FileResponse(config.FRONTEND_DIR / "index.html", headers={"Cache-Control": "no-cache"})
