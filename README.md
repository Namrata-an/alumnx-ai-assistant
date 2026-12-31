# Alumnx AI Assistant

A WhatsApp-style AI agent for Alumnx AI Labs, built for the AI FDE Talent Hunt. It works like WhatsApp and uses the colours of alumnx.com. It

- answers questions about Alumnx **only from its Knowledge Base**, and says so when the answer is not there
- reads a resume (PDF or Word) and recommends ranked jobs from the **Alumnx Jobs portal through MCP**
- opens from a small mascot in the corner of a sample web page, or full screen at `#chat`
- suggests questions on the first visit, and remembers chats across visits
- reads a photo of a resume in the browser, so the photo itself is never uploaded
- asks once per chat how it went (Happy, Neutral or Not happy, with an optional comment), after 5 minutes or from the star button
- has a separate dashboard for the Alumnx team at `/dashboard`: conversations, questions, tokens and cost by day, stage and chat, question types, questions it could not answer, and how users feel (**Human Provided** and **AI Evaluated** kept apart)

## How it works

![Architecture](docs/architecture.png)

Gemini gets the message, the recent chat and four tools. It picks a tool, the code runs it, and Gemini writes the reply from the result.

| Tool | What it does |
|---|---|
| `search_knowledge_base` | Finds the best 5 passages with meaning search and keyword search |
| `read_resume` | Turns the cleaned resume into skills, experience and qualifications |
| `search_jobs_by_keyword` | Searches Alumnx Jobs by title |
| `search_jobs_by_resume` | Searches Alumnx Jobs with the resume, then ranks the results |

## Why it is built this way

| Decision | Reason |
|---|---|
| `gemini-3.1-flash-lite` for every LLM step | Lowest cost, and the facts are already in the tool results |
| Chunks follow the document's headings | Fee and schedule tables are never cut in half |
| PostgreSQL with pgvector | One database for chats, costs and both kinds of search. With 58 chunks, exact search is fast |
| Meaning and keyword results joined with reciprocal rank fusion | Keyword search catches exact words such as "GST"; meaning search catches different wording |
| Ranking in Python, not by the LLM | Free, repeatable and easy to explain: 60% skills, 25% experience, 15% location |
| 30 jobs are requested and 5 are shown | The portal's order is a starting point. Each card explains which skills match and which are missing |
| Job cards use portal data directly | The LLM never writes a job link, so it cannot invent one |
| Two separate interfaces | Visitors see a simple chat. Costs and analytics are only for the Alumnx team |
| Sentiment is labelled after the reply is sent | The user does not wait for it |

## Safety

- The API key and MCP link are read only from environment variables and are never logged.
- `post_job` cannot be called: the code allows only the two search tools, and a test checks it.
- Name, phone, email and links are removed from a resume **before** it is stored or sent to the AI. The file is never saved. Name removal is a best effort based on the top of the resume.
- Chats open only in the browser that created them. Deleting a chat deletes its resume text.
- The dashboard shows no chat messages, only the comments users write for the team and a one-line AI reason per chat. It has no login in this demo, so a real launch should add one. Message limits protect the budget.

## Run it

You need Python 3.13 and Node 22 or newer. No database install is needed.

```
python -m venv .venv
.venv\Scripts\activate            (Mac or Linux: source .venv/bin/activate)
pip install -r backend/requirements-dev.txt
cd devdb && npm install && cd ..
cd frontend && npm install && npm run build && cd ..
```

Copy `.env.example` to `.env` and fill in the key and the MCP link. Then use two terminals:

```
cd devdb && npm start
```
```
cd backend && python -m uvicorn app.main:app --port 8000
```

Open http://localhost:8000 for the visitor side and http://localhost:8000/dashboard for the company side. The first start takes about 2 minutes to index the Knowledge Base, because the key allows 30 requests a minute.

## Test it

```
cd backend
python -m pytest          free: uses a fake Gemini and a fake jobs portal
python -m app.check       checks the real key and MCP link
python eval/run.py        asks the real assistant 24 questions, about Rs 2
```

Last result with the real model: 24 of 24 passed (31 December 2026), Rs 0.07 per question on average.

If Avast antivirus is installed, its Web Shield damages MCP replies. Use `python dev.py serve`, `python dev.py check` and `python dev.py eval` instead. The reason is explained in `backend/dev.py`.

## Deploy it

The app runs on Vercel with a free Neon PostgreSQL database.

1. Import this repository in Vercel.
2. Add the three variables from `.env.example`. `DATABASE_URL` is the pooled connection string from Neon.
3. Deploy. The build creates the tables, indexes the Knowledge Base and builds the web pages (`backend/app/prepare.py`).

## Code map

| File in `backend/app` | Job |
|---|---|
| `main.py` | Web API |
| `agent.py` | System prompt, tools and the agent loop |
| `chunking.py`, `knowledge.py` | Splitting and searching the Knowledge Base |
| `resume.py`, `jobs.py`, `ranking.py` | Resume, MCP client and job ranking |
| `llm.py` | Every Gemini call, with token counting |
| `insights.py`, `dashboard.py` | Labels and dashboard numbers |
| `prepare.py` | Runs once in each Vercel build |
