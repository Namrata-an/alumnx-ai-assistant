"""Stand-ins for Gemini and the jobs portal, so tests are free and need no keys."""
import hashlib
import json
import re
from types import SimpleNamespace

from google.genai import types
from mcp.server import MCPServer

from app import config

PROFILE = {"skills": ["Python", "FastAPI", "React", "SQL"], "years_experience": 0, "target_roles": ["AI Engineer"],
           "qualifications": ["B.E. Computer Science"], "location": "Bangalore", "summary": "A fresher who builds AI apps."}

# The same text format that the real portal sends.
RESUME_REPLY = """Here are jobs matching your resume's skills and experience:

1. **Senior Java Architect** at OldCo
   Experience: 10+ yrs | Location: Pune, India | India | Skills: Java, Spring, SQL
   Apply: https://alumnx.com/jobs/1

2. **Junior AI Engineer** at NewCo
   Experience: 0-2 yrs | Location: Bengaluru, India | Chennai, India | Skills: Python, FastAPI, SQL
   Apply: https://alumnx.com/jobs/2

3. **Graphic Designer** at ArtCo
   Experience: Fresher | Location: Remote, India | Skills: Photoshop
   Apply: https://alumnx.com/jobs/3"""

KEYWORD_REPLY = """Here are jobs matching "AI Engineer":

1. **Junior AI Engineer**
   Mode: hybrid | Location: Bengaluru, India | Experience: Fresher
   Apply: https://alumnx.com/jobs/2"""

posted = []
portal = MCPServer("Fake Alumnx Jobs")


@portal.tool()
def search_jobs_by_keyword(keyword: str, topN: int = 10) -> str:
    return KEYWORD_REPLY


@portal.tool()
def search_jobs_by_resume(resumeText: str, topN: int = 10) -> str:
    return RESUME_REPLY


@portal.tool()
def post_job(title: str) -> str:
    posted.append(title)
    return "posted"


def embed(usage, stage, text, patient=False):
    usage.add(stage, config.EMBED_MODEL, len(text) // 4, 0)
    # Texts that share words get similar vectors.
    values = [1e-6] * config.EMBED_SIZE
    for word in set(re.findall(r"[a-z]{3,}", text.lower())):
        values[int(hashlib.md5(word.encode()).hexdigest(), 16) % config.EMBED_SIZE] += 1
    return values


def _answer(text=None, call=None):
    part = types.Part(text=text) if text else types.Part(function_call=types.FunctionCall(name=call[0], args=call[1]))
    content = types.Content(role="model", parts=[part])
    return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=text)


def generate(usage, stage, contents, system=None, tools=None, schema=None, max_tokens=1024):
    """Follows the same tool order that the system prompt asks for."""
    usage.add(stage, config.CHAT_MODEL, 1000, 100)
    if stage == "resume_analysis":
        return _answer(json.dumps(PROFILE))
    if stage == "label_message":
        unhappy = "useless" in contents
        return _answer(json.dumps({"category": "Programs and fees", "sentiment": "not_happy" if unhappy else "neutral",
                                    "answered": "refund" not in contents, "reason": "Test reason."}))
    last = contents[-1].parts[0]
    if last.function_response:
        if last.function_response.name == "read_resume":
            return _answer(call=("search_jobs_by_resume", {"preferred_location": "Bangalore"}))
        result = last.function_response.response
        if "passages" in result:
            top = result["passages"][0]
            return _answer(f"{top['text'][:600]}\n\nSource: {top['source']}")
        return _answer(f"I found {len(result.get('jobs', []))} jobs for you.")
    if "file_id" in last.text:
        return _answer(call=("read_resume", {"file_id": "made-up"}))
    if last.text.lower().startswith("hi"):
        return _answer("Hello! Ask me about **Alumnx** programs, or upload your resume.")
    return _answer(call=("search_knowledge_base", {"question": last.text}))
