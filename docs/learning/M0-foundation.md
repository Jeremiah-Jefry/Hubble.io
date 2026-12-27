# M0 - Foundation (Repo Setup)

## Concepts Used
- Repository scaffolding: establishing a predictable top-level structure (`backend/`, `frontend/`, `docs/`) before application code.
- Version-control hygiene: using `.gitignore` to prevent committing local environments, caches, build artifacts, logs, databases, and secrets.
- Environment-variable discipline: ignoring `.env`/`.env.*` while explicitly allowing `.env.example` as a placeholder template.
- Documentation-first planning: capturing product scope, architecture, and a module roadmap before implementation.
- Real-time architecture basics: separating standard HTTP request/response flows from persistent WebSocket connections for chat.

## Files Created or Changed (and why)
- `.gitignore` (changed): expanded to cover required Python/Node/tooling artifacts and secret/db/log patterns; kept existing entries. Prevents accidental commits of `venv/`, caches, env files, and local DBs.
- `README.md` (changed): replaced the placeholder with a clear Hubble pitch, planned features grouped by layer, tech stack, status, and a TODO for run instructions (deferred to Module 1).
- `docs/architecture.md` (changed): documented the client/FastAPI/database flow and WebSocket real-time path with a simple ASCII diagram; file was previously empty.
- `docs/roadmap.md` (created): added the M0-M21 module checklist and marked M0 as in progress to track planned work.
- `backend/.gitkeep` (created): ensures the empty `backend/` directory is tracked by git.
- `frontend/.gitkeep` (created): ensures the empty `frontend/` directory is tracked by git.
- `docs/learning/M0-foundation.md` (created): records module concepts, decisions, and interview Q&A per AGENTS.md.

## Key Design Decisions and Alternatives
- Kept the existing skeleton and only filled gaps (per task). Alternative: regenerate the whole repo structure, which would risk discarding intentional manual setup.
- Used a minimal ASCII architecture diagram instead of images/tools. Alternative: Mermaid or image diagrams; rejected for M0 to keep docs dependency-free and easy to review in plain text.
- Marked only M0 as in progress in the roadmap. Alternative: marking future modules or adding dates/owners; rejected as speculative and unnecessary now.
- Added `.gitkeep` files only where directories were empty. Alternative: adding placeholder code/config now; rejected because Module 0 explicitly forbids backend/frontend application code.
- Did not add a license, CI, or package manifests. Alternative: bootstrap tooling early; deferred to later modules (M1/M5/M19) to keep M0 focused.

## Interview Questions (with short answers)
1. **Why ignore `.env` but keep `.env.example`?**  
   `.env` may contain secrets and machine-specific config and must not be committed. `.env.example` documents required variables with placeholders so others can configure safely.

2. **Why separate HTTP and WebSocket flows in the architecture?**  
   HTTP fits request/response operations (CRUD, auth). WebSockets keep a persistent connection for low-latency, server-pushed chat events.

3. **Why use SQLite in dev but PostgreSQL in production?**  
   SQLite is simple and file-based for local development. PostgreSQL is robust for concurrent, multi-user production workloads and matches deployment needs.

4. **Why add `.gitkeep` files?**  
   Git does not track empty directories; `.gitkeep` preserves the intended project structure without adding real code.

5. **Why defer "how to run" instructions?**  
   The backend/frontend applications and their dependencies are not created yet (Module 1+). Writing run steps now would be guesswork and could drift from reality.
