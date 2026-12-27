# M3 - Profiles

## Concepts used
- One-to-one relationships: a `Profile` is tightly coupled to a `User` and must not exist without it. Making `profiles.user_id` both the primary key and a foreign key to `users.id` enforces at most one profile per user at the database level (`uselist=False` on the ORM side).
- Separate schema per use case: `ProfileOut` is the read shape (includes username/member_since from the joined user, never email/auth data). `ProfileUpdate` is the write shape (only editable fields, all optional for PATCH, `extra="forbid"`).
- PATCH vs PUT and `exclude_unset`: PUT would replace the whole resource; PATCH applies a partial update. `model_dump(exclude_unset=True)` means only fields the client actually sent are changed, so omitted fields are untouched while an explicit `null` can clear a nullable field.
- Data migrations: schema migrations change structure; data migrations move/backfill data. The `create profiles` revision both creates the table and inserts a profile row for every pre-existing user so existing accounts satisfy the new one-to-one invariant.
- N+1 query problem and eager loading: accessing `profile.user` lazily per row would issue one extra SELECT per profile (1+N queries). `joinedload`/`selectinload` load the related rows up front in the same query plan, keeping profile endpoints to a single query.
- `/users/me/profile` has no id in the URL (IDOR): the target resource is derived from the authenticated identity, not a client-supplied id, so a user cannot request or mutate another user's profile by guessing an id.
- Authentication vs authorization: authentication proves who the caller is (`get_current_user` / bearer token). Authorization decides what that identity may do; here the owner-only rule is enforced by always resolving the profile from `current_user`, not from a path/body id.
- Validation vs sanitization: validation rejects/normalizes bad input at the boundary (lengths, URL scheme, empty-to-None, forbidden fields). Sanitization would transform dangerous content; profile text fields are stored as plain text and are not HTML-sanitized here because escaping is the frontend's job (never render untrusted text as HTML).
- Rejected URL schemes: `website` is parsed and only `http`/`https` with a network location are accepted, so schemes like `javascript:` or `ftp:` are rejected to avoid unsafe links.

## Files created or changed (and why)
- `backend/app/models/profile.py` - `Profile` ORM model (one-to-one row keyed by `user_id`, profile fields, UTC timestamps with `onupdate` for `updated_at`).
- `backend/app/models/user.py` - added `profile` relationship (`uselist=False`, `cascade="all, delete-orphan"`, `back_populates="user"`) so ORM/User lifecycle stays consistent.
- `backend/app/models/__init__.py` - imports `Profile` so Alembic autogenerate/model metadata sees it.
- `backend/migrations/versions/d1338666ddfb_create_profiles.py` - creates `profiles` table and backfills one profile per existing user (display_name=username, UTC timestamps) using a dialect-neutral `op.execute(sa.text(...).bindparams(...))`; downgrade drops the table.
- `backend/app/schemas/profile.py` - `ProfileOut` (public-safe read view built from profile+user) and `ProfileUpdate` (strict PATCH body: strip/empty-to-None, display_name required-non-null, http/https website validation, `extra="forbid"`, `avatar_url` not updatable).
- `backend/app/services/profile_service.py` - profile lookups/updates; lowercases username, joins User+Profile, filters inactive users, eager-loads `user` to avoid N+1, applies only `exclude_unset` fields, commits and returns a refreshed profile.
- `backend/app/services/auth_service.py` - `register_user` now creates `User` with a `Profile(display_name=username)` in the same transaction/commit so a user is never created without a profile.
- `backend/app/api/profiles.py` - `GET /profiles/{username}` (auth required) returns `ProfileOut` or 404 "Profile not found" for unknown/inactive users.
- `backend/app/api/users.py` - added `GET /users/me/profile` and `PATCH /users/me/profile` (auth required, owner-only via `current_user`); existing `GET /users/me` unchanged.
- `backend/app/api/deps.py` - kept as-is (existing `get_current_user` auth dependency used by the new routes).
- `backend/app/main.py` - included the profiles router.
- `backend/app/db/types.py`, `backend/app/db/session.py` - reused as-is (UTCDateTime/utcnow, SQLite FK enforcement already present); no changes needed.
- `backend/tests/test_profiles.py` - profile creation on register, public-read rules (other user, case-insensitive, 404 unknown/inactive, 401 no token), no-email/auth leakage, PATCH semantics/validation/forbidden fields, owner isolation, timestamp behavior, cascade delete, and an automated data-migration backfill test (upgrade to pre-profiles rev, insert raw user, upgrade to head, assert backfill, downgrade/upgrade again).
- `backend/tests/conftest.py` - reused existing test fixtures (per-test SQLite engine with FK ON, migrations to head, dependency override).
- `README.md` - extended API table and example flow with the three profile endpoints.
- `docs/architecture.md` - added Module 3 data-model section with ASCII ER diagram of users, refresh_tokens, profiles.
- `docs/roadmap.md` - ticked M3.

## Key design decisions and alternatives
- PK-as-FK one-to-one (`profiles.user_id` is PK and FK) instead of a separate `id` plus a unique `user_id`: guarantees exactly one profile row per user with no extra unique index/column.
- Profile created atomically with the user in `register_user` (one commit) instead of a separate post-register step: prevents orphan users without profiles; registration rolls back as a unit on failure.
- Data backfill inside the same Alembic revision (using `op.execute` + `sa.text` bind param) instead of app-side lazy creation: keeps the invariant true for existing rows and stays dialect-neutral for SQLite/PostgreSQL.
- Separate `ProfileOut`/`ProfileUpdate` schemas instead of reusing a single model: enforces the public-vs-private view (no email/auth) and restricts writable fields (`avatar_url`/identity fields excluded, `extra="forbid"`).
- Eager loading (`joinedload`) instead of lazy access: avoids the N+1 query problem noted in the service.
- Plain-text storage + validation only (no HTML sanitization) instead of server-side sanitizing/escaping: the API stores data; the frontend is responsible for safe rendering/escaping of untrusted text.
- `/users/me/profile` (identity from token) instead of `/users/{id}/profile` for mutation: removes an IDOR vector by design.

## Interview questions (with short answers)
1. **Why is `user_id` both the primary key and a foreign key on `profiles`?**
   It enforces a strict one-to-one relationship: the FK ties every profile to an existing user, and making it the PK means a user_id can appear only once, so a user cannot have multiple profiles.
2. **What is the difference between PATCH and PUT, and why use `exclude_unset`?**
   PUT replaces the whole resource; PATCH applies a partial update. `exclude_unset=True` distinguishes "field omitted" (leave unchanged) from "field sent as null" (clear it), which is required for correct partial updates.
3. **What is the N+1 query problem and how did you avoid it?**
   Loading a list/object then accessing a lazy relation per item issues 1 query for the parent plus N for the relations. Eager loading (`joinedload`/`selectinload`) fetches the related user with the profile in one query.
4. **Why does `/users/me/profile` not take a user id, and how does that relate to IDOR?**
   The server derives the target from the authenticated token, not client input. An IDOR happens when a caller can act on another object's id; removing the id from the URL and scoping to `current_user` closes that class of bug.
5. **What is the difference between validation and sanitization here?**
   Validation checks/normalizes input (types, lengths, allowed URL schemes, empty-to-None, forbidden fields) and rejects bad data. Sanitization would alter content to make it safe to render; instead we store plain text and rely on the frontend to escape output, so we don't corrupt data or give a false sense of HTML safety.
