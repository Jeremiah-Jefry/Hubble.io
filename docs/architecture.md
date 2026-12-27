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

## Authentication (Module 2)
Passwords are stored as bcrypt hashes (fresh salt per hash, never plaintext or reversible encryption). Login accepts a username or email, equalizes timing via a dummy bcrypt hash for unknown users, and returns identical 401 errors for unknown user and wrong password. Access tokens are short-lived HS256 JWTs (`sub`, `type="access"`, `iat`, `exp`); refresh tokens are random strings stored only as SHA-256 hashes in `refresh_tokens`, rotated on every use, with reuse detection that revokes all active tokens of the user.

```text
Register:  Client --POST /auth/register {username,email,password}--> auth_service
                   --> bcrypt hash --> User row --> 201 UserOut (no password fields)

Login:     Client --POST /auth/login (form: username|email, password)--> auth_service
                   --> lookup (or DUMMY_HASH) + bcrypt verify --> issue_tokens
                   --> JWT access token + random refresh token (store SHA-256 hash)
                   <-- 200 TokenResponse {access_token, refresh_token, expires_in}

Access:    Client --Authorization: Bearer <access_token>--> deps.get_current_user
                   --> decode JWT (signature, exp, type=="access") --> load active User
                   --> route (e.g. GET /users/me) or 401 WWW-Authenticate: Bearer

Refresh:   Client --POST /auth/refresh {refresh_token}--> auth_service.refresh
                   --> SHA-256 lookup; check exists / not expired / not revoked / active user
                   --> revoke old token; if already revoked: revoke ALL active tokens (reuse)
                   --> issue NEW access + refresh pair (rotation) --> 200 TokenResponse

Logout:    Client --POST /auth/logout {refresh_token}--> revoke that token if present
                   <-- 204 (always idempotent)
```

## Data model (Modules 2-4)

```text
  +------------------------+                 +------------------------------+
  |        users           | 1            1 |          profiles            |
  +------------------------+<----------------+------------------------------+
  | id (PK)                |   FK user_id   | user_id (PK, FK users.id)    |
  | username (unique, idx) |   ON DELETE    | display_name (50)            |
  | email (unique, idx)    |   CASCADE      | headline (120, null)         |
  | password_hash (60)     |                | bio (500, null)              |
  | is_active              |                | location (100, null)         |
  | created_at (UTC)       |                | website (200, null)          |
  +------------------------+                | avatar_url (500, null)       |
     | 1             | 1                    | created_at / updated_at (UTC)|
     |               |                      +------------------------------+
     | 1..*          | 1..*
     v               v
  +------------------------------+       +---------------------------------+
  |       refresh_tokens         |       |          memberships            |
  +------------------------------+       +---------------------------------+
  | id (PK)                      |       | user_id (PK, FK users.id, CAS)  |
  | user_id (FK users.id, idx)   |       | community_id (PK, FK comm, CAS) |
  | token_hash (64, unique, idx) |       | role (owner/admin/member)       |
  | expires_at (UTC)             |       | joined_at (UTC)                 |
  | revoked_at (UTC, null)       |       | idx community_id                |
  | created_at (UTC)             |       +---------------------------------+
  +------------------------------+                      ^ 1..*
                                                        |
                                                        | 1
  +------------------------------+       +---------------------------------+
  |          invites             | 1..*  |          communities            |
  +------------------------------+------>+---------------------------------+
  | id (PK)                      | 1     | id (PK)                         |
  | community_id (FK comm, CAS)  |       | name (50)                       |
  | code (64, unique, idx)       |       | slug (40, unique, idx)          |
  | created_by (FK users, SETNULL)|      | description (500, null)         |
  | max_uses (int, null)         |       | visibility (public/private)     |
  | uses (int, default 0)        |       | created_by (FK users, SET NULL) |
  | expires_at (UTC)             |       | created_at / updated_at (UTC)   |
  | revoked_at (UTC, null)       |       +---------------------------------+
  | created_at (UTC)             |
  +------------------------------+
```

`profiles.user_id` is both PK and FK (strict one-to-one). `memberships` uses a
composite primary key `(user_id, community_id)` as an association table with a
`role` attribute, so a user can belong to many communities and has at most one
role in each. The "exactly one owner per community" invariant is maintained by
the service's atomic ownership transfer. Registering a user creates the user and
profile in a single transaction; creating a community creates the community and
its owner membership in a single transaction.

## Authorization (Module 4)

All authorization decisions live in `app/services/permissions.py`: `require_role`
checks membership + role rank (`owner` 3 > `admin` 2 > `member` 1) and raises
`PermissionDeniedError` (403); `get_visible_community` hides private communities
behind an identical 404 for nonexistent and hidden slugs. Domain errors in
`app/core/errors.py` are mapped to HTTP codes by exception handlers in
`app/main.py`, so services never raise `HTTPException`. Owner-only edits on
`/users/me/profile` derive the target from the authenticated `current_user`
(no client-supplied id, preventing IDOR). The full action x role matrix is in
[docs/permissions.md](permissions.md).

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
