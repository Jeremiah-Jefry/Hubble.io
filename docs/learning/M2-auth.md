# M2 - Authentication (Learning Notes)

## Concepts used
- **Hashing vs encryption**: Hashing is one-way; encryption is reversible with a key. Passwords must be hashed, never encrypted, so a DB leak does not reveal credentials. We store bcrypt hashes of passwords and SHA-256 hashes of refresh tokens.
- **bcrypt salt and cost**: bcrypt generates a fresh random salt per hash (embedded in the stored string) and applies a configurable work factor (cost). The salt makes identical passwords produce different hashes and defeats precomputed rainbow tables; the cost makes brute force expensive. We call `bcrypt` directly (no passlib).
- **JWT (JSON Web Token)**: A signed, Base64URL-encoded token of three parts (header, payload, signature). Our HS256 access JWT carries `sub` (user id as string), `type="access"`, `iat` and `exp`. Signing with the server's `SECRET_KEY` lets the API verify integrity and expiry statelessly; the payload is readable by anyone, so no secrets go inside it.
- **Short-lived access tokens**: They cannot be revoked individually once issued, so a short expiry (default 15 minutes) limits the damage if one leaks. Refresh tokens handle longer sessions and are revocable server-side.
- **Refresh-token rotation and reuse detection**: Each refresh revokes the presented token and issues a new pair. Presenting an already-revoked token indicates a likely theft/replay, so all active refresh tokens of that user are revoked, forcing re-login.
- **Why store refresh tokens hashed**: The raw token is only returned once at issue time. Storing only its SHA-256 digest means a database leak cannot be replayed as valid refresh tokens (unlike storing raw tokens).
- **401 vs 403**: 401 Unauthorized means authentication is missing/invalid (who are you?); 403 Forbidden means the identity is known but lacks permission (can you do this?). Auth failures here return 401 with `WWW-Authenticate: Bearer`.
- **Identical login errors and timing equalization**: Unknown users and wrong passwords return the same 401 body ("Incorrect username or password") to avoid user enumeration. Unknown users still run `verify_password` against a module-level `DUMMY_HASH` so response time does not reveal whether the account exists.
- **UTCDateTime**: A `TypeDecorator` over `DateTime(timezone=True)` that rejects naive datetimes on write, normalizes aware values to UTC, and reattaches UTC on read (SQLite strips timezone info).
- **Dependency injection / thin routers**: Routers parse HTTP and map domain errors to status codes; all logic lives in `app/services/auth_service.py`. `get_current_user` decodes the bearer token and loads the active user.

## Files created or changed (and why)
- `backend/requirements.txt` - added pinned `PyJWT`, `bcrypt`, `python-multipart`, `email-validator`.
- `backend/app/core/config.py` - added `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `JWT_ALGORITHM`.
- `backend/.env.example` - added placeholder values for the new settings.
- `backend/app/db/types.py` - `UTCDateTime` TypeDecorator + `utcnow()` helper.
- `backend/app/models/user.py`, `backend/app/models/refresh_token.py`, `backend/app/models/__init__.py` - SQLAlchemy 2.0 `Mapped`/`mapped_column` models; `__init__.py` imports all models for Alembic autogenerate.
- `backend/migrations/env.py` - imports `app.models`; supports an injected connection (`config.attributes["connection"]`) for in-memory migrations in tests.
- `backend/migrations/versions/d13cc0089f3d_create_users_and_refresh_tokens.py` - migration creating `users` and `refresh_tokens`, unique indexes, FK cascade; generated then reviewed/fixed (removed undefined `app.db.types` reference, cleaned imports/types).
- `backend/app/core/security.py` - bcrypt hash/verify, `DUMMY_HASH`, JWT create/decode, refresh token generation/hashing.
- `backend/app/schemas/auth.py`, `backend/app/schemas/__init__.py` - request/response Pydantic models with byte-based password validation and `ConfigDict(from_attributes=True)` on `UserOut`.
- `backend/app/services/auth_service.py`, `backend/app/services/__init__.py` - `register_user`, `authenticate`, `issue_tokens`, `refresh`, `logout` with domain errors (`ConflictError`, `AuthError`).
- `backend/app/api/deps.py` - `oauth2_scheme`, `get_current_user` (401 + `WWW-Authenticate: Bearer`).
- `backend/app/api/auth.py`, `backend/app/api/users.py` - thin routers for register/login/refresh/logout and `/users/me`.
- `backend/app/main.py` - includes auth and users routers; `/health` stays public.
- `backend/tests/conftest.py` - creates schema via Alembic migrations (not `create_all`), fresh in-memory engine per test so tables start clean, overrides `get_db`.
- `backend/tests/test_auth.py`, `test_security.py`, `test_types.py` - full coverage of registration, login, tokens, refresh rotation/reuse, logout, hashing, and UTCDateTime.
- `README.md`, `docs/architecture.md`, `docs/roadmap.md` - Auth API table/flow, authentication diagram, M2 tick.

## Key design decisions and alternatives
- **bcrypt directly (not passlib/python-jose)**: fewer layers, current maintained packages, no passlib/bcrypt version incompatibility.
- **Byte-length password validation (8-72 bytes)**: bcrypt silently truncates after 72 bytes; validating UTF-8 byte length prevents surprising collisions.
- **Alembic migration for test schema (not `create_all`)**: tests exercise the exact migration path used in production; `render_as_batch=True` makes SQLite work.
- **Refresh token rotation + reuse detection**: stateless JWTs cannot be revoked, so refresh tokens are DB-backed and rotated to detect theft; alternative (non-rotating refresh tokens) cannot detect replay.
- **Identical errors + DUMMY_HASH**: blocks enumeration and timing side channels; alternative (different "user not found" message) leaks account existence.
- **Thin routers + service layer**: business rules are testable without HTTP; routers only translate to status codes.

## Known limitations (to address later)
- No rate limiting on login/register/refresh (brute-force and credential-stuffing exposure).
- No email verification yet; any email address can be registered.
- Refresh token is returned in the JSON body; move it to an `httpOnly`, `Secure`, `SameSite` cookie in the hardening module.

## Interview Q&A
1. **Q: Why hash passwords instead of encrypting them?**
   A: Hashing is one-way, so a database compromise does not reveal passwords. Encryption is reversible and would require protecting a key that the app itself needs.
2. **Q: What does bcrypt's salt and cost do?**
   A: A unique random salt per password defeats rainbow tables and makes identical passwords hash differently; the cost factor slows each guess to resist brute force.
3. **Q: What is inside an access JWT and why short-lived?**
   A: Header (algorithm), payload (`sub`, `type`, `iat`, `exp`), and signature. It is stateless and cannot be revoked individually, so a short expiry (15 min) limits exposure if stolen.
4. **Q: How does refresh-token rotation with reuse detection work?**
   A: Each refresh revokes the presented token and issues a new pair. Re-presenting a revoked token signals theft, so all active tokens for that user are revoked.
5. **Q: Why do unknown users and wrong passwords return the same 401 and run a dummy hash?**
   A: Identical responses prevent account enumeration; the dummy bcrypt check equalizes response timing so an attacker cannot infer whether the username exists.
