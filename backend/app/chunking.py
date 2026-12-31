"""Splits the Knowledge Base by its own headings.

One section is one chunk, so a fee is never separated from its program name.
Two sections hold many separate items and are split further: the curriculum
table (one chunk per week) and the success stories (one chunk per person).
"""
import re
from dataclasses import dataclass

MAX_CHARS = 2000  # about 500 tokens


@dataclass(frozen=True)
class Chunk:
    heading: str
    content: str


def _clean(text):
    text = re.sub(r"\\([^\w\s|])", r"\1", text)      # \. \& \+ become . & +
    text = re.sub(r"\*{1,3}", "", text)              # bold and italic marks
    text = re.sub(r"!\[[^\]]*\]\[[^\]]*\]", "", text)  # images
    text = re.sub(r"^\* ?", "- ", text, flags=re.M)
    return re.sub(r"[ \t]{2,}", " ", text).strip()


def _split_long(text):
    """Split between paragraphs and repeat the last sentence of the previous part."""
    if len(text) <= MAX_CHARS:
        return [text]
    parts, current = [], ""
    for paragraph in text.split("\n\n"):
        if current and len(current) + len(paragraph) > MAX_CHARS:
            parts.append(current)
            current = re.split(r"(?<=[.!?])\s+", current)[-1][:300]
        current = f"{current}\n\n{paragraph}".strip()
    return parts + [current]


def _curriculum(body):
    rows = [line for line in body.splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in rows[0].strip("|").split("|")]
    for row in rows[2:]:
        cells = [_clean(cell.replace("\\|", "/")) for cell in re.split(r"(?<!\\)\|", row.strip().strip("|"))]
        yield cells[0], "\n".join(f"{name}: {cell}" for name, cell in zip(names, cells))
    rest = "\n".join(line for line in body.splitlines() if not line.startswith("|"))
    weeks = "; ".join(_clean(re.split(r"(?<!\\)\|", row)[2]) for row in rows[2:])
    yield "Overview", f"Six weekly themes: {weeks}\n\n{_clean(rest)}"


def _stories(body):
    intro, *people = re.split(r"\n(?=\*\*[^*]+\*\*\s{2,})", "\n" + body)
    for person in people:
        name = re.match(r"\*\*(.+?)\*\*", person).group(1)
        yield name, _clean(person)
    names = ", ".join(" ".join(_clean(p.splitlines()[0]).split()) for p in people)
    yield "Overview", f"{_clean(intro)}\n\nAlumni in these stories: {names}"


def split(markdown):
    chunks, path = [], []
    parts = re.split(r"^(#{1,3}) (.+)$", markdown, flags=re.M)
    # parts = [text before the first heading, marks, title, body, marks, title, body, ...]
    for marks, title, body in zip(parts[1::3], parts[2::3], parts[3::3]):
        path = path[: len(marks) - 1] + [_clean(title)]
        heading, body = " > ".join(path), body.strip()
        if not body:
            continue
        if title.startswith("**Curriculum"):
            items = _curriculum(body)
        elif "Success stories" in title and len(marks) == 2:
            items = _stories(body)
        else:
            chunks += [Chunk(heading, text) for text in _split_long(_clean(body))]
            continue
        chunks += [Chunk(f"{heading} > {name}", text) for name, text in items]
    return chunks
