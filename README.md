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

## How to Run
TODO: Module 1 will add backend setup and run instructions.

## Status
In development.
