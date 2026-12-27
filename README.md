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

## Status
In development.
