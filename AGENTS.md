# Hubble: agent rules

## Project
Hubble is a community platform: members join communities, chat in real time,
post to a feed, and network with each other (a mix of Discord, Slack, WhatsApp,
Instagram, Twitter and LinkedIn ideas). Many communities, each with roles
(owner, admin, member). Portfolio project, so code quality matters more than
feature count.

## Stack
- Backend: Python 3.11+, FastAPI, SQLAlchemy 2.0 (DeclarativeBase, Mapped,
  mapped_column), Alembic, pydantic-settings, PyJWT, bcrypt
- Frontend: React + Vite
- DB: SQLite in dev, PostgreSQL in production
- Real-time: native FastAPI WebSockets
- Tests: pytest + httpx; lint: ruff (backend), eslint (frontend)
- Server: `uvicorn[standard]` (plain uvicorn has no WebSocket support)

## Layout
hubble/
  backend/app/{main.py, core/, db/, api/, models/, schemas/, services/}
  backend/tests/, backend/migrations/
  frontend/
  docs/

## Rules
1. Read the relevant files before editing. Never assume their contents.
2. Work on ONE module at a time. Do not start the next module.
3. Small, reviewable changes. Do not rewrite working code unless asked.
4. Never invent libraries, functions or APIs. If unsure, check the installed
   package or its docs.
5. Never create real secrets. Use `.env.example` with placeholders only.
   Never commit `.env`. Required settings must make the app fail on startup
   when missing; no fallback secrets.
6. All config comes from environment variables.
7. Run the checks after each step. If one fails, fix it. Never weaken or
   delete a test to make it pass.
8. Do NOT run git commit, git push, or change git history. Leave changes
   uncommitted for my review.
9. If a requirement is ambiguous, pick the simplest option and state the
   assumption in the report.

## Checks (run those that exist)
- Backend: `cd backend && ruff check . && pytest -q`
- Frontend: `cd frontend && npm run lint && npm run build`
- Boot: `cd backend && uvicorn app.main:app` starts without errors

## Learning notes (required for every module)
At the end of each module, create `docs/learning/M<number>-<topic>.md` with:
the concepts used, every file created or changed and why it exists, the key
design decisions and the alternatives not chosen, and 5 interview questions
a reviewer could ask about this module, with short answers.

## End-of-module report (required)
List: files changed, what was done, check results (pasted output),
assumptions made, anything left undone. Then STOP and wait for approval.