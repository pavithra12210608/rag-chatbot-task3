# RAG Chatbot â€” Task 3: Background Processing, Streaming \& Docker

An authenticated Retrieval-Augmented Generation (RAG) chatbot built with
**FastAPI**, **MySQL**, **Celery + Redis**, **ChromaDB** and **Gemini**.

Task 3 builds on Task 2 (auth, documents, sessions, history-aware RAG) and adds:

|Area|What changed|
|-|-|
|Background processing|`/upload` saves the file, creates a `pending` record, queues a Celery task and returns **HTTP 202** immediately. The worker extracts â†’ chunks â†’ embeds â†’ stores, moving the status `pending â†’ processing â†’ completed / failed`.|
|Status tracking|New `GET /documents/{id}/status`; `GET /documents` now shows `status`, `error\_message`, `processed\_at`. Sessions can only be created for `completed` documents.|
|Streaming|New `POST /chat/stream` (Server-Sent Events) using Gemini streaming. Sources are sent at the end, the full answer is saved to MySQL. `POST /chat` still works.|
|Health|`/health` (Basic Auth) now checks **MySQL and Redis**.|
|Migrations \& config|Alembic manages the schema (no manual SQL). All settings live in one pydantic-settings `Settings` class loaded from `.env`.|
|Docker|`docker compose up --build` runs `api`, `worker`, `mysql` and `redis`, with persistent volumes.|

\---

## Project structure

```
rag-chatbot-task3/
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ main.py                 FastAPI app, includes all routers
â”‚   â”œâ”€â”€ core/                   config.py (Settings), database.py, security.py
â”‚   â”œâ”€â”€ models/                 SQLAlchemy models: user, document, chat
â”‚   â”œâ”€â”€ schemas/                Pydantic request/response models
â”‚   â”œâ”€â”€ api/                    routers: health, auth, documents, sessions, chat
â”‚   â”œâ”€â”€ services/               document\_processor, embeddings, llm, rag,
â”‚   â”‚                           vector\_store (+ chroma\_store / pgvector\_store)
â”‚   â””â”€â”€ workers/                celery\_app.py, tasks.py
â”œâ”€â”€ alembic/                    env.py + versions/0001 â€¦ 0003
â”œâ”€â”€ docker/entrypoint-api.sh    runs "alembic upgrade head", then uvicorn
â”œâ”€â”€ postman/                    Postman collection (Task 3)
â”œâ”€â”€ scripts/                    inspect\_chroma.py, test\_llm.py (manual helpers)
â”œâ”€â”€ tests/                      pytest suite (no servers / API keys needed)
â”œâ”€â”€ Dockerfile
â”œâ”€â”€ docker-compose.yml
â”œâ”€â”€ .dockerignore
â”œâ”€â”€ .env.example
â”œâ”€â”€ alembic.ini
â””â”€â”€ requirements.txt
```

\---

## Configuration

All settings are read from environment variables / `.env` by
`app/core/config.py`. Nothing secret is hard-coded.

```powershell
copy .env.example .env      # Windows
# cp .env.example .env      # Linux / Mac
```

Then fill in at least: `GEMINI\_API\_KEY`, `DATABASE\_URL`, `JWT\_SECRET\_KEY`,
`HEALTH\_USERNAME`, `HEALTH\_PASSWORD` and (for Docker) the `MYSQL\_\*` values.
`.env` is in `.gitignore`; `.env.example` is committed.

|Variable|Purpose|
|-|-|
|`DATABASE\_URL`|MySQL URL (`mysql+pymysql://user:pass@localhost:3306/db`)|
|`REDIS\_URL`|Celery broker/result backend (`redis://localhost:6379/0`)|
|`JWT\_SECRET\_KEY`, `JWT\_ALGORITHM`, `ACCESS\_TOKEN\_EXPIRE\_MINUTES`|JWT auth|
|`GEMINI\_API\_KEY`, `GEMINI\_MODEL`|Gemini LLM|
|`UPLOAD\_DIR`, `PROFILE\_PICTURE\_DIR`|Local storage folders|
|`MAX\_UPLOAD\_SIZE\_MB`|Upload size limit (HTTP 413 when exceeded)|
|`VECTOR\_STORE`|`chroma` (default) or `pgvector`|
|`HEALTH\_USERNAME`, `HEALTH\_PASSWORD`|Basic Auth for `/health`|

\---

## Option A â€” Run locally (FastAPI + Celery + Redis)

Keep **three terminals** open in the project folder.

### 1\. Install

```powershell
python -m venv venv
venv\\Scripts\\activate            # Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
```

### 2\. Start Redis (Docker, no password)

```powershell
docker run -d --name redis -p 6379:6379 redis
```

### 3\. Create the database schema with Alembic

Create an empty MySQL database (e.g. `rag\_chatbot\_db`), set `DATABASE\_URL`
in `.env`, then:

```powershell
alembic upgrade head
```

> \*\*Already have the Task 2 tables?\*\* Back up the database first, then run
> the same command. Migrations `0001` and `0002` detect existing tables and
> columns and only create what is missing, so existing rows are kept. You do
> \*\*not\*\* need `alembic stamp`. Existing rows with an old status value (for
> example `uploaded`) are not changed automatically and need a manual check.

### 4\. Terminal 1 â€” FastAPI

```powershell
uvicorn app.main:app --reload
```

### 5\. Terminal 2 â€” Celery worker

```powershell
# Windows
celery -A app.workers.celery\_app worker --pool=solo --loglevel=info

# Linux / Mac
celery -A app.workers.celery\_app worker --loglevel=info
```

Open Swagger at http://localhost:8000/docs.

\---

## Option B â€” Run everything with Docker

Requires Docker Desktop. Make sure `.env` exists (copy from `.env.example`)
and contains `GEMINI\_API\_KEY`, `JWT\_SECRET\_KEY`, `HEALTH\_\*` and the `MYSQL\_\*`
values. Use letters and digits only in `MYSQL\_PASSWORD`.

```powershell
docker compose up --build
```

This starts four services:

|Service|What it does|
|-|-|
|`api`|Runs `alembic upgrade head`, then FastAPI on http://localhost:8000|
|`worker`|Celery worker (same image, different command) processing uploads|
|`mysql`|MySQL 8.4 (host port `3307`, so it does not clash with a local MySQL)|
|`redis`|Redis 7 (internal only)|

* `api` waits until MySQL and Redis pass their health checks. It runs
`alembic upgrade head` before it reports healthy.
* `worker` waits for MySQL, Redis and the healthy `api`, so the tables exist
before it starts.
* Inside Docker, services use service names: `mysql+pymysql://â€¦@mysql:3306/â€¦`
and `redis://redis:6379/0`. `docker-compose.yml` sets these automatically,
so the same `.env` works for local and Docker runs.
* `.env` is **not** copied into the image (`.dockerignore`); it is passed at
runtime through `env\_file`.
* Named volumes keep data between restarts: `mysql\_data`, `uploads`,
`profile\_pictures`, `chroma` (vector database), `hf\_cache` (embedding model),
`redis\_data`.

```powershell
docker compose logs -f worker      # watch background processing
docker compose down                # stop, data is kept
docker compose up                  # start again, data is still there
docker compose down -v             # stop and delete all data
```

The first upload takes longer because the worker downloads the embedding
model once (it is cached in the `hf\_cache` volume afterwards).

\---

## API overview

|API|Method|Auth|Notes|
|-|-|-|-|
|`/health`|GET|Basic|**Updated** â€“ MySQL + Redis status (503 if one is down)|
|`/auth/register`, `/auth/login`|POST|â€“|Unchanged|
|`/auth/me`, `/auth/me/password`, `/auth/me/profile-picture`|GET/PATCH/POST|JWT|Unchanged|
|`/upload`|POST|JWT|**Updated** â€“ returns 202 with status `pending`|
|`/documents`|GET|JWT|**Updated** â€“ includes status, error\_message, processed\_at|
|`/documents/{document\_id}/status`|GET|JWT|**New** â€“ own documents only (404 otherwise)|
|`/sessions`|POST|JWT|**Updated** â€“ 409 unless the document is `completed`|
|`/sessions`, `/sessions/{id}/messages`|GET|JWT|Unchanged|
|`/chat`|POST|JWT|Unchanged (JSON answer)|
|`/chat/stream`|POST|JWT|**New** â€“ SSE streaming answer|

### Upload â†’ 202 Accepted

```json
{
  "document\_id": 101,
  "filename": "employee\_policy.pdf",
  "status": "pending",
  "message": "Document uploaded. Processing has started."
}
```

### Status

```json
{
  "document\_id": 101,
  "status": "completed",
  "error\_message": null,
  "processed\_at": "2026-11-24T10:15:30"
}
```

Failed documents show `"status": "failed"` and a readable `error\_message`
(e.g. *"The PDF file is corrupted or cannot be read."*).

### Streaming chat

```powershell
curl.exe -N -X POST http://localhost:8000/chat/stream `
  -H "Authorization: Bearer <token>" `
  -H "Content-Type: application/json" `
  -d '{\\"session\_id\\": 1, \\"question\\": \\"How many leave days can I carry forward?\\"}'
```

```
data: Employees

data: can

data: carry
...
data: \[SOURCES] \[{"document\_name": "employee\_policy.pdf", "page": 2, "filename": "employee\_policy.pdf", "chunk\_index": 4, "distance": 0.31}]

data: \[DONE]
```

* The answer arrives word by word. `\[SOURCES]` is always the last data
message before `\[DONE]`.
* The complete question and answer are saved to `chat\_messages` after the
stream finishes.
* If Gemini fails before streaming starts the API returns **502** with a
JSON error; if it fails mid-stream, `data: \[ERROR] â€¦` is sent before
`\[DONE]`.

\---

## Postman

Import `postman/RAG\_Chatbot\_Task3.postman\_collection.json`. Set the
collection variables `email`, `password`, `health\_username`,
`health\_password`. **Login** saves the token automatically, **Upload**
saves `document\_id`, **Create Session** saves `session\_id`, so the folders
can be run top to bottom:

login â†’ upload â†’ status (repeat until `completed`) â†’ session â†’ chat â†’ stream.

\---

## Logs

The worker logs every task with the document ID and duration, e.g.

```
Document processing STARTED: document\_id=7 filename='employee\_policy.pdf'
document\_id=7 split into 42 chunks.
Document processing COMPLETED: document\_id=7 chunks=42 time\_taken=6.81s
Document processing FAILED: document\_id=8 time\_taken=0.05s error=The PDF file is corrupted or cannot be read.
```

\---

## Database migrations

```powershell
alembic upgrade head                                   # create / update schema
alembic downgrade -1                                   # undo last migration
alembic revision --autogenerate -m "describe change"   # after editing models
```

|Revision|Change|
|-|-|
|`0001`|Creates `users`, `documents`, `chat\_sessions`, `chat\_messages` (skips tables that already exist)|
|`0002`|Adds `documents.error\_message`, `documents.processed\_at`; default status `pending` (skips columns that already exist)|
|`0003`|Adds `documents.processing\_started\_at`, the claim timestamp used by the worker|

`alembic downgrade -1` removes only the newest change. Downgrading `0002`
drops the two Task 3 columns, so it is only for development databases.

\---

## Vector store

ChromaDB (folder `data/chroma`, a Docker volume) is the default. The worker
writes chunks and the API reads them; each search opens a fresh Chroma client
so chunks written by the worker are visible immediately.

The Task 2 PostgreSQL + pgvector store is still available: set
`VECTOR\_STORE=pgvector` and the `POSTGRES\_\*` variables. Its table and
extension are created automatically. With Docker, start the optional database
with `docker compose --profile pgvector up --build`.

Task 3 adds a `user\_id` column to the pgvector table, and retrieval filters on
both `user\_id` and `document\_id`. Chunks stored before this change have no
`user\_id`, so they are not searchable until their document is processed again
(for example, upload it again or re-run processing). Those chunks are only a
concern for pgvector databases.

Chunks now record the PDF **page number**, which is returned in sources.

\---

## Tests

```powershell
pytest -q
```

The tests use a temporary SQLite database, a temporary Chroma folder, fake
embeddings and a fake Gemini, so they need no running servers or API keys.
Before any test creates or drops tables, a guard checks that the database is
a SQLite file inside the test's temporary folder, and refuses to run otherwise.
The test setup also overrides `CELERY\_\*`, `REDIS\_URL`, `POSTGRES\_HOST` and
`POSTGRES\_PASSWORD` from your `.env`, and forces `VECTOR\_STORE=chroma`, so the
tests do not reach your real Redis or PostgreSQL.

The suite covers: upload (202, pending, validation, duplicates, queue failure),
the worker lifecycle (completed, failed, empty text, claim and duplicate
delivery, stale-claim takeover, lost ownership), status ownership, the session
rule, `/health` (Basic Auth, MySQL, Redis, closing the Redis client), `/chat`
and `/chat/stream` (parts, sources before `\[DONE]`, saved history, LLM errors,
ownership), profile-picture validation, pgvector filtering, upload orphan
cleanup, the Alembic migrations (upgrade, downgrade, adopting an existing Task 2
schema without losing rows), and that the models match the migrations.

## Verification status

What was run and passed, on Python 3.11 with SQLite and mocked services:

* Full suite: 37 tests passed (20 original, 17 new). The five tests that were
previously deselected are included and pass.
* The new tests were also run against the original code. 13 of them fail there,
which shows they detect the defects they target.
* Alembic offline SQL generation for MySQL produces the expected DDL for the
full migration chain on an empty database.

Not verified in this environment:

* **Docker and Docker Compose** (Docker is not installed here). The Compose
file was checked as YAML only. Build, health checks and volumes are untested.
* **A live MySQL 8.4 database.** The idempotent `0001`/`0002` path is tested on
SQLite only. Test it on a copy of your Task 2 database before using it on real
data.
* **A live Gemini call.** No API key was used.
* **A live pgvector database.** The pgvector filter is tested with a recording
fake connection.
* **Windows** commands and the Streamlit UI.
* **Live Redis / Celery.** Tests call the task body directly and mock queueing.
