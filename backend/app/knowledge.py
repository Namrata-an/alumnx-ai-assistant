"""Loads the Knowledge Base into PostgreSQL and searches it."""
import hashlib
import logging
import re

from . import chunking, config, db, llm

log = logging.getLogger("knowledge")
RESULTS = 5


def _vector(values):
    return "[" + ",".join(f"{value:.7g}" for value in values) + "]"


def sync():
    """Make the chunks table match the Knowledge Base file. Only new text is embedded."""
    chunks = {}
    for chunk in chunking.split(config.KB_FILE.read_text(encoding="utf-8")):
        key = f"{config.EMBED_MODEL}\n{chunk.heading}\n{chunk.content}"
        chunks[hashlib.sha256(key.encode()).hexdigest()] = chunk
    with db.transaction() as conn:
        for key, chunk in chunks.items():
            conn.execute(
                "INSERT INTO chunks (hash, heading, content) VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                (key, chunk.heading, chunk.content))
        conn.execute("DELETE FROM chunks WHERE NOT hash = ANY(%s)", (list(chunks),))

    # Text is saved first, so keyword search works even while embedding is running.
    usage = llm.Usage()
    for row in db.rows("SELECT hash, heading, content FROM chunks WHERE embedding IS NULL"):
        values = llm.embed(usage, "kb_indexing", f"title: {row['heading']} | text: {row['content']}", patient=True)
        db.run("UPDATE chunks SET embedding = %s::vector WHERE hash = %s", (_vector(values), row["hash"]))
    save_usage(usage)
    log.info("Knowledge Base ready: %d chunks, %d newly embedded", len(chunks), len(usage.calls))
    return len(chunks), len(usage.calls)


def save_usage(usage, conversation_id=None, message_id=None, conn=None):
    sql = """INSERT INTO llm_calls (conversation_id, message_id, stage, model, input_tokens, output_tokens, cost_usd)
             VALUES (%s, %s, %s, %s, %s, %s, %s)"""
    for call in usage.calls:
        params = (conversation_id, message_id, call["stage"], call["model"],
                  call["input_tokens"], call["output_tokens"], call["cost_usd"])
        conn.execute(sql, params) if conn else db.run(sql, params)


# Meaning search and keyword search each make a ranked list. Reciprocal rank
# fusion joins them: a chunk scores 1 / (60 + position) in each list it is in.
SEARCH_SQL = """
WITH words AS (
    SELECT replace(plainto_tsquery('english', %(question)s)::text, '&', '|')::tsquery AS query
), by_meaning AS (
    SELECT hash, row_number() OVER (ORDER BY embedding <=> %(vector)s::vector) AS position
    FROM chunks WHERE embedding IS NOT NULL
    ORDER BY position LIMIT 15
), by_keyword AS (
    SELECT hash, row_number() OVER (ORDER BY ts_rank_cd(search, query, 1) DESC) AS position
    FROM chunks, words WHERE search @@ query
    ORDER BY position LIMIT 15
)
SELECT heading, content,
       COALESCE(1.0 / (60 + m.position), 0) + COALESCE(1.0 / (60 + k.position), 0) AS score
FROM chunks LEFT JOIN by_meaning m USING (hash) LEFT JOIN by_keyword k USING (hash)
WHERE m.hash IS NOT NULL OR k.hash IS NOT NULL
ORDER BY score DESC LIMIT %(limit)s
"""


COMPANY = re.compile(r"\s*\b(?:(?:at|by|from|in|of|with)\s+)?alumnx(?:\s+ai)?(?:\s+labs?)?(?:'s|’s)?(?=\W|$)", re.I)


def search_words(question):
    """Drop the company name: it is in nearly every section, so it hides the words that matter."""
    shorter = COMPANY.sub("", question).strip()
    return shorter if len(re.findall(r"\w+", shorter)) >= 4 else question


def source_name(heading):
    """A short section name to show under an answer."""
    *_, parent, name = ["", *heading.split(" > ")]
    return f"{parent}, {name}" if re.fullmatch(r"Overview|Week \d", name) else name


def search(question, usage, limit=RESULTS):
    question = search_words(question)
    values = llm.embed(usage, "search_embedding", f"task: question answering | query: {question}")
    return db.rows(SEARCH_SQL, {"question": question, "vector": _vector(values), "limit": limit})
