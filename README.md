# Hubble

Hubble is a community platform where people join communities, chat in real time, post to a feed, and network with each other. It blends ideas from Discord, Slack, WhatsApp, Instagram, Twitter, and LinkedIn into one portfolio-focused product built around many communities with role-based membership (owner, admin, member).

## Planned Features

### Foundation
- Project setup, tooling, and environment configuration
- Backend core with FastAPI and database migrations
- Authentication and user profiles

### Chat
- Community channels and message history
- Real-time messaging over WebSockets
- Direct messages and chat UI

### Feed
- Posts, likes, and comments
- Image uploads
- Following and personalized feed UI

### Networking
- Member directory and search
- Connections and skill tags
- Notifications and presence

### Production
- Docker, PostgreSQL, and CI
- Security hardening
- Deployment and demo

## Tech Stack
- Backend: Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, pydantic-settings, PyJWT, bcrypt
- Frontend: React + Vite
- Database: SQLite in development, PostgreSQL in production
- Real-time: Native FastAPI WebSockets
- Tests/Lint: pytest + httpx, ruff (backend), eslint (frontend)
- Server: `uvicorn[standard]`

## How to Run (Backend)

### Prerequisites
- Python 3.11+
- Git

### Setup
1. Create and activate a virtual environment in `backend/`.

Windows (PowerShell):
```powershell
cd backend
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:
```bash
cd backend
python3.11 -m venv venv
source venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create your local env file from the template and set a real secret key:
```bash
cp .env.example .env
```
Generate a key and paste it into `backend/.env` as `SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

4. Apply migrations:
```bash
alembic upgrade head
```

5. Start the API:
```bash
uvicorn app.main:app --reload
```

Health check: `GET http://127.0.0.1:8000/health`

### Checks
```bash
cd backend
ruff check .
pytest -q
```

## API Endpoints

| Method | Path | Auth | Body | Response |
| --- | --- | --- | --- | --- |
| GET | `/health` | Public | - | `200 {"status":"ok","database":"ok"}` |
| POST | `/auth/register` | Public | JSON `{username, email, password}` | `201 UserOut` / `409` |
| POST | `/auth/login` | Public | form `username` (username or email) + `password` | `200 TokenResponse` / `401` |
| POST | `/auth/refresh` | Public | JSON `{refresh_token}` | `200 TokenResponse` / `401` |
| POST | `/auth/logout` | Public | JSON `{refresh_token}` | `204` |
| GET | `/users/me` | Bearer access token | - | `200 UserOut` / `401` |
| GET | `/profiles/{username}` | Bearer access token | - | `200 ProfileOut` / `404` (no email) |
| GET | `/users/me/profile` | Bearer access token | - | `200 ProfileOut` / `401` |
| PATCH | `/users/me/profile` | Bearer access token | JSON partial `ProfileUpdate` | `200 ProfileOut` / `422` |
| POST | `/communities` | Bearer access token | JSON `CommunityCreate` | `201 CommunityOut` / `409` / `422` |
| GET | `/communities?query=&limit=&offset=` | Bearer access token | - | `200 {items,total,limit,offset}` (public only) |
| GET | `/communities/mine` | Bearer access token | - | `200 [CommunityOut]` |
| GET | `/communities/{slug}` | Bearer access token | - | `200 CommunityOut` / `404` (hidden private) |
| PATCH | `/communities/{slug}` | admin+ (visibility: owner) | JSON partial `CommunityUpdate` | `200 CommunityOut` / `403` / `404` |
| DELETE | `/communities/{slug}` | owner | - | `204` / `403` / `404` |
| POST | `/communities/{slug}/join` | Bearer access token | - | `200 CommunityOut` / `404` (public only) |
| POST | `/communities/{slug}/leave` | member / admin | - | `204` / `409` (owner) |
| GET | `/communities/{slug}/members?limit=&offset=` | public: any user; private: members | - | `200 {items,total,limit,offset}` |
| PATCH | `/communities/{slug}/members/{username}/role` | owner | JSON `{"role":"admin"\|"member"}` | `200 MemberOut` / `403` |
| DELETE | `/communities/{slug}/members/{username}` | admin (members), owner (admins+members) | - | `204` / `403` / `409` |
| POST | `/communities/{slug}/transfer-ownership` | owner | JSON `{"username"}` | `204` / `403` / `404` |
| POST | `/communities/{slug}/invites` | admin+ | JSON `InviteCreate` | `201 InviteOut` / `403` |
| GET | `/communities/{slug}/invites` | admin+ | - | `200 [InviteOut]` / `403` |
| DELETE | `/communities/{slug}/invites/{invite_id}` | admin+ | - | `204` / `403` / `404` |
| POST | `/invites/accept` | Bearer access token | JSON `{"code"}` | `200 CommunityOut` / `404` |

See [docs/permissions.md](docs/permissions.md) for the full role permission matrix.

Example flow (form-encoded login, JSON for the other endpoints):
```bash
# 1. Register
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@example.com","password":"password123"}'

# 2. Log in (the "username" form field accepts a username OR an email)
curl -X POST http://127.0.0.1:8000/auth/login \
  -d "username=alice&password=password123"

# 3. Call /users/me with the access_token from step 2
curl http://127.0.0.1:8000/users/me \
  -H "Authorization: Bearer <access_token>"

# 4. Rotate the refresh token (old refresh token is revoked)
curl -X POST http://127.0.0.1:8000/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<refresh_token>"}'

# 5. Log out with the current refresh token
curl -X POST http://127.0.0.1:8000/auth/logout \
  -H "Content-Type: application/json" \
  -d '{"refresh_token":"<refresh_token>"}'

# 6. View your own profile or someone else's (public view omits email)
curl http://127.0.0.1:8000/users/me/profile \
  -H "Authorization: Bearer <access_token>"
curl http://127.0.0.1:8000/profiles/bob \
  -H "Authorization: Bearer <access_token>"

# 7. Update your own profile partially
curl -X PATCH http://127.0.0.1:8000/users/me/profile \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"headline":"Building Hubble"}'
```

## Status
In development.
