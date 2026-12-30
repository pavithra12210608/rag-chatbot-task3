# How to Run the RAG Chatbot (Task 3)

There are two ways to run the project:

- **Part A: with Docker.** One command starts everything (API, Celery worker, MySQL, Redis).
- **Part B: locally without Docker.** You run FastAPI, the Celery worker and Redis yourself.

Both use the same `.env` file. Run every command from the project folder
(the folder that has `docker-compose.yml` and `requirements.txt`).

---

## Step 0: Create the `.env` file (needed for both ways)

1. Copy the example file:

   ```powershell
   copy .env.example .env
   ```
   (Linux / Mac: `cp .env.example .env`)

2. Open `.env` and fill in these values:

   | Variable | What to put |
   |----------|-------------|
   | `GEMINI_API_KEY` | Your Gemini API key |
   | `JWT_SECRET_KEY` | Any long random text (e.g. 40+ characters) |
   | `HEALTH_USERNAME` / `HEALTH_PASSWORD` | Login for the `/health` API |
   | `DATABASE_URL` | Only for the local run (Part B): your local MySQL URL |
   | `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` | Only for Docker (Part A). Use letters and digits only in the passwords. |

   If you already have a `.env` from Task 2, copy it into this folder and
   add the missing variables from `.env.example`.

> Never commit `.env` to GitHub. It is already listed in `.gitignore`.

---

# Part A: Run with Docker

### A1. Requirements
- Install **Docker Desktop** and start it. Wait until it says *"Engine running"*.

### A2. Check `.env`
Make sure these lines exist in `.env` (example values):

```
MYSQL_ROOT_PASSWORD=rootpass123
MYSQL_DATABASE=rag_chatbot_db
MYSQL_USER=rag_user
MYSQL_PASSWORD=ragpass123
GEMINI_API_KEY=your_real_key
JWT_SECRET_KEY=some_long_random_secret_text_1234567890
HEALTH_USERNAME=admin
HEALTH_PASSWORD=admin123
```

You do **not** need to change `DATABASE_URL` or `REDIS_URL` for Docker.
`docker-compose.yml` automatically points them to the `mysql` and `redis`
containers.

### A3. Start everything

```powershell
docker compose up --build
```

The first build takes several minutes because it downloads PyTorch and the
other libraries. It starts four containers:

| Container | Purpose |
|-----------|---------|
| `rag-api` | Runs `alembic upgrade head` (creates the tables), then FastAPI on port 8000 |
| `rag-worker` | Celery worker that processes uploaded documents |
| `rag-mysql` | MySQL database (reachable from your PC on port **3307**) |
| `rag-redis` | Redis message broker |

The API is ready when the `rag-api` logs show:
`Uvicorn running on http://0.0.0.0:8000`

### A4. Open the API
- Swagger UI: http://localhost:8000/docs
- Postman: use `http://localhost:8000` as the base URL

### A5. Useful Docker commands

```powershell
docker compose up -d --build        # start in the background
docker compose logs -f worker       # watch document processing logs
docker compose logs -f api          # watch API logs
docker compose ps                   # list containers and their status
docker compose down                 # stop (data is KEPT)
docker compose up                   # start again (old data is still there)
docker compose down -v              # stop and DELETE all data (fresh start)
```

### A6. Docker troubleshooting
- **Port 8000 already in use:** stop your local `uvicorn` first.
- **Port 3307 already in use:** change `MYSQL_HOST_PORT` in `.env`.
- **Changed the MySQL passwords after the first run:** run `docker compose down -v` once, because MySQL keeps the old password in its volume.
- **First upload is slow:** the worker downloads the embedding model once. It is cached afterwards.

---

# Part B: Run locally (without Docker for the app)

You need **3 terminals**: (1) Redis, (2) FastAPI, (3) Celery worker.

### B1. Requirements
- Python 3.11 or 3.12
- MySQL Server running locally (e.g. MySQL 8 on port 3306)
- Redis. On Windows the easiest way is Docker (only for Redis):
  `docker run -d --name redis -p 6379:6379 redis`
  If you don't use Docker at all, install Memurai (a Redis-compatible
  server for Windows) or run Redis inside WSL.

### B2. Create the MySQL database
Open MySQL Workbench or the MySQL command line and run:

```sql
CREATE DATABASE rag_chatbot_db;
```

(Only the empty database is needed. Alembic creates the tables.)

### B3. Set `.env` for local use

```
DATABASE_URL=mysql+pymysql://root:YOUR_MYSQL_PASSWORD@localhost:3306/rag_chatbot_db
REDIS_URL=redis://localhost:6379/0
VECTOR_STORE=chroma
```

### B4. Create a virtual environment and install packages

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```
(Linux / Mac: `source venv/bin/activate`)

### B5. Create the tables with Alembic

```powershell
alembic upgrade head
```

> **If you reuse the Task 2 database** (its tables already exist), run this instead:
> ```powershell
> alembic stamp 0001
> alembic upgrade head
> ```
> This only adds the new `error_message` and `processed_at` columns.

### B6. Terminal 1: start Redis
```powershell
docker run -d --name redis -p 6379:6379 redis
```
(If the container already exists: `docker start redis`)

### B7. Terminal 2: start FastAPI
```powershell
venv\Scripts\activate
uvicorn app.main:app --reload
```
Open http://localhost:8000/docs

### B8. Terminal 3: start the Celery worker
```powershell
venv\Scripts\activate

# Windows
celery -A app.workers.celery_app worker --pool=solo --loglevel=info

# Linux / Mac
celery -A app.workers.celery_app worker --loglevel=info
```

When you upload a document, the processing logs appear in **this** terminal,
not in the FastAPI terminal.

### B9. Local troubleshooting
- **`/health` shows redis "down":** Redis is not running. Start it (B6).
- **Upload returns 503:** Redis is not reachable, so the task could not be queued.
- **Document stays "pending":** the Celery worker (B8) is not running.
- **`Access denied for user` / `Unknown database`:** check `DATABASE_URL` and that the database exists (B2).
- **Old Task 2 documents give no answers:** they were stored in pgvector. Upload them again, or set `VECTOR_STORE=pgvector` plus the `POSTGRES_*` variables.

---

# Part C: Test the full flow (same for Docker and local)

Import `postman/RAG_Chatbot_Task3.postman_collection.json` into Postman,
set the collection variables `email`, `password`, `health_username` and
`health_password`, then run the requests in this order:

1. **Health:** `GET /health` (Basic Auth). It shows `database` and `redis` status.
2. **Register:** `POST /auth/register`
3. **Login:** `POST /auth/login`. The token is saved automatically.
4. **Upload:** `POST /upload` (choose a PDF/TXT). Returns **202** with status `pending`.
5. **Status:** `GET /documents/{id}/status`. Repeat until the status is `completed`.
6. **Create session:** `POST /sessions`. Only works once the document is `completed`.
7. **Chat:** `POST /chat` returns the normal JSON answer.
8. **Chat stream:** `POST /chat/stream` returns the answer word by word, then `[SOURCES]` and `[DONE]`.

To see streaming in a terminal (replace the token and session id):

```powershell
curl.exe -N -X POST http://localhost:8000/chat/stream `
  -H "Authorization: Bearer YOUR_TOKEN" `
  -H "Content-Type: application/json" `
  -d '{\"session_id\": 1, \"question\": \"What is this document about?\"}'
```

---

# Part D: Run the automated tests (optional)

```powershell
venv\Scripts\activate
pytest -q
```

The tests use SQLite, fake embeddings and a fake Gemini, so they need no
MySQL, Redis or API key.
