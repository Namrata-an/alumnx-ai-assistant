import io
import uuid

import docx
import pytest
from test_units import RESUME


@pytest.fixture
def visitor():
    return {"X-Visitor-Id": str(uuid.uuid4())}


def send(client, visitor, text, conversation_id=None):
    response = client.post("/api/chat", headers=visitor, json={"text": text, "conversation_id": conversation_id})
    if response.status_code == 200:  # the browser does this after showing the reply
        path = f"/api/conversations/{response.json()['conversation']['id']}/label"
        assert client.post(path, headers=visitor).status_code == 204
    return response


def test_question_is_answered_from_the_knowledge_base_with_token_costs(client, visitor):
    data = send(client, visitor, "Who won GATE at IIT Hyderabad?").json()
    question, answer = data["messages"]
    assert question["role"] == "user"
    assert "Saathvik" in answer["content"]
    assert "source" not in answer["content"].lower()  # saved for checking, never shown to the visitor
    from app import db
    assert "Source:" in db.one("SELECT content FROM messages WHERE id = %s", (answer["id"],))["content"]
    assert "usage" not in answer  # costs are for the company, not the visitor

    [costs] = client.get(f"/api/dashboard/conversations/{data['conversation']['id'][:8]}").json()
    assert [call["stage"] for call in costs["usage"]] == ["choose_tool", "search_embedding", "write_reply", "label_message"]
    assert all(call["cost_usd"] > 0 for call in costs["usage"])
    assert "Saathvik" not in str(costs)


def test_chats_are_saved_and_private(client, visitor):
    chat = send(client, visitor, "hi").json()["conversation"]
    send(client, visitor, "hi again", chat["id"])
    assert [c["id"] for c in client.get("/api/conversations", headers=visitor).json()] == [chat["id"]]
    opened = client.get(f"/api/conversations/{chat['id']}", headers=visitor).json()
    assert len(opened["messages"]) == 4

    stranger = {"X-Visitor-Id": str(uuid.uuid4())}
    path = f"/api/conversations/{chat['id']}"
    assert client.get(path, headers=stranger).status_code == 404
    assert client.delete(path, headers=stranger).status_code == 404
    assert send(client, stranger, "hi", chat["id"]).status_code == 404
    assert client.put(f"{path}/feedback", headers=stranger, json={"value": "happy"}).status_code == 404
    assert client.get("/api/conversations").status_code == 422


def test_resume_gives_ranked_jobs_and_stores_no_personal_details(client, visitor):
    from app import db
    document = docx.Document()
    document.add_paragraph(RESUME)
    file = io.BytesIO()
    document.save(file)
    response = client.post("/api/resume", headers=visitor, files={"file": ("Priya_Resume.docx", file.getvalue())})
    question, answer = response.json()["messages"]
    assert [job["title"] for job in answer["jobs"]] == ["Junior AI Engineer", "Senior Java Architect"]
    assert "file_id" not in question["content"]
    stored = str(db.rows("SELECT * FROM resumes")) + str(db.rows("SELECT * FROM messages"))
    assert "Priya" not in stored and "98765" not in stored

    chat_id = response.json()["conversation"]["id"]
    assert client.delete(f"/api/conversations/{chat_id}", headers=visitor).status_code == 204
    assert not db.rows("SELECT 1 FROM resumes WHERE conversation_id = %s", (chat_id,))


def test_text_from_a_resume_photo_works_too(client, visitor):
    response = client.post("/api/resume", headers=visitor, data={"text": RESUME})
    assert response.json()["messages"][1]["jobs"]
    assert client.post("/api/resume", headers=visitor, data={"text": "a cat"}).status_code == 400
    assert client.post("/api/resume", headers=visitor).status_code == 400


def test_dashboard_separates_human_and_ai_sentiment(client, visitor):
    def counts():
        rows = client.get("/api/dashboard").json()["sentiment"]
        totals = {}
        for row in rows:  # one row per topic
            key = (row["source"], row["sentiment"])
            totals[key] = totals.get(key, 0) + row["count"]
        return totals

    before = counts()
    chat = send(client, visitor, "hi").json()["conversation"]
    send(client, visitor, "hi, this is useless", chat["id"])
    middle = counts()
    assert middle[("ai", "not_happy")] == before.get(("ai", "not_happy"), 0) + 1  # one chat counts once

    path = f"/api/conversations/{chat['id']}"
    assert client.put(f"{path}/feedback", headers=visitor, json={"value": "best"}).status_code == 422
    rating = {"value": "happy", "comment": "Quick answers"}
    assert client.put(f"{path}/feedback", headers=visitor, json=rating).status_code == 204
    assert client.get(path, headers=visitor).json()["conversation"]["feedback"] == "happy"
    after = counts()
    assert after[("human", "happy")] == before.get(("human", "happy"), 0) + 1
    assert after.get(("ai", "not_happy"), 0) == middle[("ai", "not_happy")] - 1  # moved, not counted twice
    assert "Quick answers" in client.get("/api/dashboard").text

    text = client.get("/api/dashboard").text
    assert "useless" not in text and visitor["X-Visitor-Id"] not in text


def test_bad_input_is_refused(client, visitor):
    assert send(client, visitor, "   ").status_code == 400
    assert send(client, visitor, "x" * 1001).status_code == 400
    assert client.post("/api/resume", headers=visitor, files={"file": ("a.pdf", b"hello")}).status_code == 400
    assert client.get("/api/conversations", headers=visitor).json() == []


def test_failed_reply_leaves_no_empty_chat(client, visitor, monkeypatch):
    from app import llm

    def fail(*args, **kwargs):
        raise llm.AssistantUnavailable("Please try again.")
    monkeypatch.setattr(llm, "generate", fail)
    response = send(client, visitor, "hi")
    assert (response.status_code, response.json()["detail"]) == (503, "Please try again.")
    assert client.get("/api/conversations", headers=visitor).json() == []


def test_dashboard_counts_questions_the_bot_could_not_answer(client, visitor):
    before = client.get("/api/dashboard").json()["totals"]
    chat = send(client, visitor, "What is the refund policy?").json()["conversation"]
    data = client.get("/api/dashboard").json()
    assert data["totals"]["unanswered"] == before["unanswered"] + 1
    assert next(c for c in data["conversations"] if c["id"] == chat["id"][:8])["unanswered"] == 1
    assert next(c for c in data["conversations"] if c["id"] == chat["id"][:8])["ai_reason"] == "Test reason."
    assert len(data["activity"]) == 7 and data["activity"][-1]["questions"] == data["totals"]["questions"]
    assert data["activity"][-1]["conversations"] == data["totals"]["conversations"]
    assert len(client.get("/api/dashboard?days=1").json()["activity"]) == 24
