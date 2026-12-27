# Architecture

Hubble is a web application with a React client, a FastAPI server, and a relational database. The client sends HTTP requests for standard actions (auth, profiles, communities, posts, feed). The FastAPI server validates requests, applies business rules, and reads/writes data through SQLAlchemy. SQLite is used in development and PostgreSQL in production.

For real-time chat, the client opens a persistent WebSocket connection to the FastAPI server. When a user sends a message, the server authenticates the connection, persists the message to the database, and broadcasts it to other connected clients in the same channel or conversation.

## Backend structure (Module 1)
The backend is a Python package (`backend/app`) rather than flat scripts so imports are stable (`app.*`), tests can import the app the same way production does, and Alembic/uvicorn share one entrypoint.

- `app/main.py` - FastAPI app factory/wiring: creates the app, configures CORS, and includes routers.
- `app/core/` - cross-cutting configuration. `config.py` loads/validates environment settings via pydantic-settings; required secrets have no defaults so startup fails fast when misconfigured.
- `app/db/` - database plumbing. `base.py` defines the SQLAlchemy `DeclarativeBase` metadata for models/migrations; `session.py` builds the engine, session factory, and `get_db()` dependency (and enables SQLite foreign-key enforcement per connection).
- `app/api/` - HTTP routers grouped by concern (e.g. `health.py`). Routers validate/translate HTTP and delegate to services/models in later modules.
- `app/models/`, `app/schemas/`, `app/services/` - reserved for ORM models, Pydantic schemas, and business logic (added in feature modules).
- `tests/` - pytest suite using FastAPI `TestClient` and dependency overrides; tests set env vars before importing the app to keep config isolated.
- `migrations/` - Alembic environment and versioned schema migrations; URL/metadata come from app code, not hardcoded.

## Request Flow (ASCII)

```text
                    HTTP (REST API)
  +-----------+  --------------------->  +-------------------+        +----------------------+
  |  React    |  <---------------------  |  FastAPI server   | <----> |  Database            |
  |  client   |     JSON responses       |  (API + services) |  ORM   |  (SQLite / Postgres) |
  +-----------+                          +-------------------+        +----------------------+
        ^                                          ^
        |                                          |
        |        WebSocket (real-time messages)    |
        +------------------------------------------+
                 connect / send / receive events
```

## WebSocket Path
1. Client authenticates and opens a WebSocket connection to the server.
2. Server verifies the user and subscribes the connection to the relevant channel/conversation.
3. Client sends a message event over the socket.
4. Server validates, stores the message in the database, and broadcasts it to connected members.
5. Connected clients receive the event and update the UI in real time.
