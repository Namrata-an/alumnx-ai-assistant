"""Searches the Alumnx Jobs portal through MCP.

Only the two search tools are ever called. post_job is not reachable from here.
"""
import asyncio
import logging
import re

from mcp import Client

from . import config

log = logging.getLogger("jobs")
KEYWORD_TOOL = "search_jobs_by_keyword"
RESUME_TOOL = "search_jobs_by_resume"
ALLOWED_TOOLS = {KEYWORD_TOOL, RESUME_TOOL}
TIMEOUT_SECONDS = 40


class JobsUnavailable(Exception):
    pass


async def _call(server, tool, text, count):
    async with Client(server) as client:
        listed = {item.name: item.input_schema for item in (await client.list_tools()).tools}
        arguments = {_text_argument(listed[tool]): text}
        if "topN" in listed[tool].get("properties", {}):
            arguments["topN"] = count
        result = await client.call_tool(tool, arguments)
        if result.is_error:
            raise RuntimeError("the portal returned an error")
        return parse(result)


def _text_argument(schema):
    """The name of the tool's text input: the required one if there is one."""
    names = list(schema.get("properties", {}))
    return next(iter(schema.get("required") or names))


def portal():
    """Where to connect. dev.py replaces this on a PC where antivirus damages the replies."""
    return config.MCP_URL


def search(tool, text, count=10, server=None):
    if tool not in ALLOWED_TOOLS:
        raise PermissionError(f"Tool not allowed: {tool}")
    if server is None and not config.MCP_URL:
        raise JobsUnavailable("The Alumnx Jobs link is not set up.")
    try:
        found = asyncio.run(asyncio.wait_for(_call(server or portal(), tool, text, count), TIMEOUT_SECONDS))
    except Exception as error:
        # The error text may contain the private MCP link, so only its type is logged.
        log.warning("Job search failed: %s", type(error).__name__)
        raise JobsUnavailable("The Alumnx Jobs portal did not reply.") from None
    return list({job["url"]: job for job in found}.values())


# ---- Reading the portal's reply ----
#
# The portal sends a numbered text list. Each job looks like this:
#
#   1. **AI Automation Engineer** at DataBeat
#      Experience: 0-3 yrs | Location: Hyderabad, India | India | Skills: Python, SQL
#      Apply: https://alumnx.com/jobs/7896e8d9
#
# A location can itself contain " | ", so fields are split at their labels.

LABELS = "Mode|Experience|Location|Skills"


def parse(result):
    text = "\n".join(block.text for block in result.content if getattr(block, "text", None))
    jobs = []
    for block in re.split(r"\n(?=\s*\d+\.\s+\*\*)", "\n" + text):
        title = re.search(r"\d+\.\s+\*\*(.+?)\*\*(?:[ \t]+at[ \t]+(.+))?", block)
        link = re.search(r"https://\S+", block)
        if not title or not link:
            continue
        fields = dict(re.findall(rf"({LABELS}):\s*(.*?)\s*(?=\|\s*(?:{LABELS}):|$)", block, flags=re.M))
        places = [place.strip() for place in fields.get("Location", "").split("|")]
        # "Hyderabad, India | India" means Hyderabad, so a bare country is dropped if a city is known.
        cities = [place for place in places if "," in place] or places
        jobs.append({
            "title": title[1].strip(),
            "company": (title[2] or "").strip(),
            "location": " / ".join(place for place in cities if place),
            "mode": fields.get("Mode", ""),
            "experience": fields.get("Experience", ""),
            "skills": [skill.strip() for skill in fields.get("Skills", "").split(",") if skill.strip()],
            "url": link.group().rstrip(".,)"),
        })
    return jobs
