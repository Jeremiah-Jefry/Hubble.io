# M1 - Backend Core (Learning Notes)

## Concepts used
- **ASGI and uvicorn[standard]**: FastAPI is an ASGI app (async server gateway interface). `uvicorn` is the ASGI server that runs it; the `[standard]` extra installs `httptools`, `uvloop`/watchfiles, and `websockets` support so the same server can serve HTTP and (later) native WebSockets. Plain `uvicorn` lacks WebSocket extras.
- **Settings and env vars**: `pydantic-settings` loads config from environment variables (and `.env`) into a typed `Settings` object. Required fields with no default (like `SECRET_KEY`) fail validation at startup, preventing insecure fallback secrets. Config is centralized via a cached `get_settings()`.
- **Engine / Session / Base**: SQLAlchemy `Engine` manages DB connections; `SessionLocal` (sessionmaker) creates per-request `Session` objects; `DeclarativeBase` (`Base`) holds model metadata used by ORM models and Alembic. SQLite needs `check_same_thread=False` for FastAPI's threaded usage and an explicit `PRAGMA foreign_keys=ON` listener because SQLite does not enforce FKs by default.
- **Dependency injection with Depends**: FastAPI's `Depends(get_db)` provides a DB session per request and guarantees cleanup via the generator's `finally` block. Tests override dependencies with `app.dependency_overrides`.
- **Alembic migrations**: Alembic versions schema changes. `env.py` reads the DB URL from app settings and `target_metadata` from `Base.metadata` (single source of truth). `render_as_batch=True` supports SQLite's limited ALTER TABLE. An empty baseline revision establishes the migration chain.
- **Why tests set env vars before importing the app**: `config.py`/`session.py` resolve settings at import time (`get_settings()` builds the engine). Setting `SECRET_KEY` and `DATABASE_URL` in `os.environ` before importing ensures tests don't read a real `.env`, don't require a real secret, and never touch `hubble.db` (in-memory SQLite is used).

## Files created or changed (and why)
- `backend/requirements.txt` - pinned runtime/dev dependencies for reproducible installs.
- `backend/app/__init__.py`, `backend/app/core/__init__.py`, `backend/app/db/__init__.py`, `backend/app/api/__init__.py`, `backend/tests/__init__.py` - mark directories as Python packages for stable `app.*` imports.
- `backend/app/core/config.py` - pydantic-settings config; validates required `SECRET_KEY`, exposes defaults, cached `get_settings()`.
- `backend/app/db/base.py` - SQLAlchemy 2.0 `DeclarativeBase` metadata root.
- `backend/app/db/session.py` - engine, SQLite connect args/FK pragma hook, `SessionLocal`, and `get_db()` dependency.
- `backend/app/api/health.py` - `GET /health` endpoint; verifies DB with `SELECT 1`, returns 503 on failure.
- `backend/app/main.py` - FastAPI app wiring, CORS from settings, router inclusion.
- `backend/ruff.toml` - lint config (line-length 100, E/F/I/UP/B).
- `backend/.env.example` - placeholder env template (no real secrets) with key-generation command.
- `backend/alembic.ini` - Alembic config; `sqlalchemy.url` left empty (URL comes from env/app).
- `backend/migrations/env.py` - Alembic env wired to app settings + `Base.metadata`, `render_as_batch=True`.
- `backend/migrations/versions/bbcde3178f5d_baseline.py` - empty baseline migration.
- `backend/migrations/script.py.mako`, `backend/migrations/README` - Alembic-generated support files.
- `backend/tests/conftest.py` - sets test env before imports, in-memory SQLite engine (`StaticPool`), `get_db` override, `client` fixture.
- `backend/tests/test_health.py` - health success and DB-failure (503) tests.
- `backend/tests/test_config.py` - config validation tests (missing/short SECRET_KEY, CORS default).
- `README.md` - backend run/check instructions.
- `docs/architecture.md` - backend structure/package rationale.
- `docs/roadmap.md` - marked M1 complete.

## Key design decisions and alternatives
- **Fail-fast SECRET_KEY (no default)**: chosen for security; alternative (hardcoded/default secret) was rejected because it risks accidental insecure deployments.
- **Settings read at import / cached**: simple and explicit; alternative (lazy per-request settings) adds indirection and can hide misconfig until first request.
- **`get_db()` generator dependency**: ensures session close on success/exception; alternative (manual session management in routes) is error-prone.
- **SQLite FK pragma via engine connect event**: guarantees enforcement per connection; alternative (rely on DB default) is unsafe because SQLite defaults FK enforcement off.
- **Alembic URL/metadata from app code**: single source of truth; alternative (hardcode URL in `alembic.ini`) drifts from env config.
- **In-memory SQLite + StaticPool for tests**: fast, isolated, no `hubble.db` touch; alternative (file-based test DB) is slower and risks leftover files.
- **App as package (not flat files)**: stable imports for uvicorn/tests/alembic; alternative (flat scripts) breaks import paths as project grows.

## Interview Q&A
1. **Q: Why does the app fail when `SECRET_KEY` is missing instead of using a default?**
   A: A default secret would silently run in an insecure state and could be deployed by accident. Fail-fast validation forces explicit configuration per environment.
2. **Q: Why set env vars in `conftest.py` before importing the app?**
   A: The app reads settings and builds the DB engine at import time. Pre-setting env vars isolates tests from local `.env`/real DB and satisfies required config without side effects.
3. **Q: Why enable `PRAGMA foreign_keys=ON` for SQLite?**
   A: SQLite parses FK constraints but does not enforce them by default. The connect-event hook turns enforcement on for every connection so relational integrity is real in dev/tests.
4. **Q: What does FastAPI `Depends(get_db)` buy you?**
   A: It injects a per-request session and centralizes lifecycle management; the generator's `finally` closes the session even on errors, preventing leaks.
5. **Q: Why keep Alembic's URL/metadata in `env.py` instead of `alembic.ini`?**
   A: It derives config from the same env-driven settings and model metadata as the app, avoiding drift and ensuring migrations target the actual schema.
