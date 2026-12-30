# DocChat frontend

A React + TypeScript web app for the RAG document assistant backend. It lets a
user register, upload PDF/TXT documents, watch them process, and ask questions
with normal or streaming answers, with sources for each answer.

The backend is not changed by this app. It talks only to the existing API.

## Stack

- React 19, TypeScript 5.9, Vite 8
- Tailwind CSS 4, Lucide icons
- React Router 7
- `fetch` for JSON and SSE streaming; `XMLHttpRequest` for upload progress
- `react-markdown` + `remark-gfm` (raw HTML in answers is not rendered)
- Vitest + Testing Library for unit tests

## Requirements

- Node.js 22 LTS (Vite 8 needs Node 20.19+ or 22.12+)
- The backend running locally (default `http://127.0.0.1:8001`)

## Run on Windows (PowerShell)

Open two PowerShell windows in the project folder.

**Window 1: backend** (from the repository root, with its own `.env` file):

```powershell
python -m uvicorn app.main:app --reload --port 8001
```

Swagger is at http://127.0.0.1:8001/docs.

**Window 2: frontend** (from `frontend`):

```powershell
Copy-Item .env.example .env.local   # first time only; never commit .env.local
npm install                         # first time only
npm run dev
```

Open http://localhost:5173.

The Vite dev server forwards `/api/*` to the backend, so the browser never calls
the backend directly and no CORS setup is needed.

If your backend runs on another port, change `BACKEND_URL` in `.env.local`.

### Other commands

```powershell
npm run test        # unit tests (single run)
npm run typecheck   # TypeScript check
npm run build       # type check + production bundle into dist/
npm run preview     # serve dist/ locally
```

> These commands were run and checked on Linux. The Windows PowerShell steps
> above have not been run on a Windows machine yet.

## Configuration

| Variable | Where | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | Browser (bundled) | Path the browser calls. Default `/api`. Not a secret. |
| `BACKEND_URL` | Dev server only | Backend address for the dev proxy. Default `http://127.0.0.1:8001`. |

Do not put secrets (JWT secret, database passwords, API keys) in any frontend
variable. Everything prefixed `VITE_` is shipped to the browser.

## Project structure

```
frontend/
  src/
    components/
      common/        buttons, fields, alerts, modal, page header
      layout/        app shell, sidebar, route guards, auth layout
      dashboard/     stat cards
      documents/     drop zone, status badge, document list
      chat/          sessions sidebar, message bubble, markdown, sources, composer
    context/         AuthContext (session, expiry), ToastContext
    hooks/           useStatusPolling (document processing)
    pages/           Login, Register, Dashboard, Documents, Chat, Profile, NotFound
    services/        http (auth header, 401, errors), auth, documents, chat, token storage
    types/           API response types (match the backend schemas)
    utils/           SSE reader, formatting, validation
    test/            test setup and a captured SSE fixture
```

## Backend endpoints used

| Method | Path | Used for |
|---|---|---|
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Sign in (form-encoded; email sent as `username`) |
| GET | `/auth/me` | Current user, session restore |
| PATCH | `/auth/me` | Update name |
| PATCH | `/auth/me/password` | Change password |
| POST | `/auth/me/profile-picture` | Upload profile picture |
| POST | `/upload` | Upload a document (202, processing starts) |
| GET | `/documents` | Document list |
| GET | `/documents/{id}/status` | Processing status (polled until done) |
| GET | `/sessions` | Chat sessions |
| POST | `/sessions` | Start a chat for a completed document |
| GET | `/sessions/{id}/messages` | Chat history |
| POST | `/chat` | Normal (non-streaming) answer with sources |
| POST | `/chat/stream` | Streaming answer (SSE: words, `[SOURCES]`, `[ERROR]`, `[DONE]`) |

## Behaviour

- **Sessions:** the access token is kept in `sessionStorage` (cleared when the
  tab closes). Tokens expire after 30 minutes; the app signs the user out a
  little before that and shows a notice. A 401 from any call also ends the
  session once. Expired tokens are not sent to the server.
- **Processing:** after upload, status is polled every 2 seconds for 30 seconds,
  then every 5 seconds, for at most 10 minutes per document. Polling stops when
  a document is `completed` or `failed`.
- **Chat:** only completed documents can start a chat. Enter sends, Shift+Enter
  adds a line. The mode (Streaming or Standard) is remembered in `localStorage`.
- **Streaming:** if the connection drops before `[DONE]`, the partial text is
  kept and marked as not saved, because the backend saves nothing for an
  unfinished answer.

## Verification status

Checked against the real backend (API, Celery worker, Redis, SQLite, ChromaDB),
with the Gemini call and the embedding model replaced by deterministic stand-ins
in a test copy. A real Gemini key was not available.

Browser-tested (headless Chromium, through the Vite proxy):

- Registration, validation, duplicate handling, login (wrong password, success),
  protected routes, post-login redirect, sign-out.
- Document upload, live status change to Completed, a failed document with its
  reason, and client-side file-type rejection.
- Starting a chat from the picker (only completed documents selectable), streamed
  and standard answers with markdown, sources, copy, reload restoring history.
- Streaming failures: server error mid-answer, stream cut before `[DONE]`,
  backend unreachable, and a 502 before streaming starts. A failed exchange is
  not kept after reload.
- Expired token at load, a forged token rejected by the server, profile update,
  password change, profile picture (real image accepted, disguised file rejected).
- Phone (390 px) and tablet (820 px) layouts: no horizontal overflow; the
  navigation drawer opens and navigates.

Unit tests: 52 passing (SSE parser against a real backend capture, token
handling, HTTP session rules, validation, formatting, Markdown safety,
composer keyboard behaviour, and the PATCH method regression).

Not verified: Windows, real Gemini answers, drag-and-drop upload (the browse
button path is tested), dark mode (not implemented).

## Known limitations (from the backend)

- **No CORS on the backend.** The dev proxy avoids this. A production deployment
  needs the app and API on one origin (reverse proxy) or CORS added to the backend.
- **Sources are not stored.** They appear on the live answer but are gone after
  a reload, because message history returns only text.
- **No delete** for documents or chats, and no way to rename a chat.
- **Profile pictures cannot be displayed.** No endpoint serves the image, and
  `profile_picture_path` in the upload response is an internal path, which the UI
  does not show. The preview shows only the file chosen in the current session.
- **Logout is client-side.** The server has no logout or token revocation; a
  token stays valid until it expires.
- **No token refresh.** After 30 minutes the user signs in again.
- A streamed word that is exactly `[DONE]` would end the stream early. The
  model is unlikely to produce that, but the protocol cannot tell it apart.

## Troubleshooting

- **"Cannot reach the server"**: the backend is not running, or `BACKEND_URL`
  points to the wrong port. Check http://127.0.0.1:8001/docs.
- **Sign-in keeps failing with 401**: confirm the account exists (register first)
  and that you are using the email, not the name.
- **Documents stay "Pending"**: the Celery worker is not running, or Redis is
  down. Upload returns 503 in that case, with the reason.
- **Blank page after changing `.env.local`**: restart `npm run dev`. Vite reads
  environment files at startup.
