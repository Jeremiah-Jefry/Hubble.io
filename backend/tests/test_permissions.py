import re
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.community import Community
from tests.helpers_communities import (
    auth,
    create_community,
    login,
    register,
)

# action,                          non_member, member, admin, owner
MATRIX = [
    ("browse_public", 200, 200, 200, 200),
    ("list_mine", 200, 200, 200, 200),
    ("get_detail", 200, 200, 200, 200),
    ("update_name", 403, 403, 200, 200),
    ("update_visibility", 403, 403, 403, 200),
    ("delete", 403, 403, 403, 204),
    ("join_public", 200, 200, 200, 200),
    ("leave", 404, 204, 204, 409),
    ("list_members", 200, 200, 200, 200),
    ("change_role", 403, 403, 403, 200),
    ("remove_member", 403, 403, 204, 204),
    ("transfer_ownership", 403, 403, 403, 204),
    ("create_invite", 403, 403, 201, 201),
    ("list_invites", 403, 403, 200, 200),
    ("revoke_invite", 403, 403, 204, 204),
    ("accept_invite", 200, 200, 200, 200),
]


@pytest.fixture(scope="module")
def perm_env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_sqlite_fk(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    connection = engine.connect()
    cfg.attributes["connection"] = connection
    try:
        command.upgrade(cfg, "head")
        connection.commit()
    finally:
        connection.close()

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        for name in ("owner", "admin", "member", "outsider"):
            register((c, SessionLocal), name, f"{name}@example.com")
        tokens = {
            "owner": login((c, SessionLocal), "owner"),
            "admin": login((c, SessionLocal), "admin"),
            "member": login((c, SessionLocal), "member"),
            "non_member": login((c, SessionLocal), "outsider"),
        }
        yield (c, SessionLocal), tokens
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_communities(perm_env):
    (_, SessionLocal), _ = perm_env
    with SessionLocal() as db:
        db.execute(delete(Community))
        db.commit()


def _setup(ctx_client, tokens, slug, visibility="public"):
    c, _ = ctx_client
    r = create_community(ctx_client, tokens["owner"], slug=slug, visibility=visibility)
    assert r.status_code == 201, r.text
    for role in ("admin", "member"):
        assert c.post(f"/communities/{slug}/join", headers=auth(tokens[role])).status_code == 200
    if visibility == "public":
        assert (
            c.patch(
                f"/communities/{slug}/members/admin/role",
                json={"role": "admin"},
                headers=auth(tokens["owner"]),
            ).status_code
            == 200
        )
    else:
        for role in ("admin", "member"):
            inv = c.post(f"/communities/{slug}/invites", json={}, headers=auth(tokens["owner"]))
            assert inv.status_code == 201
            assert c.post(
                "/invites/accept", json={"code": inv.json()["code"]}, headers=auth(tokens[role])
            ).status_code == 200
        assert (
            c.patch(
                f"/communities/{slug}/members/admin/role",
                json={"role": "admin"},
                headers=auth(tokens["owner"]),
            ).status_code
            == 200
        )
    return {"slug": slug, **tokens}


def _call(ctx_client, action, role, ctx):
    c, _ = ctx_client
    token = ctx[role]
    slug = ctx["slug"]

    if action == "browse_public":
        return c.get("/communities", headers=auth(token))
    if action == "list_mine":
        return c.get("/communities/mine", headers=auth(token))
    if action == "get_detail":
        return c.get(f"/communities/{slug}", headers=auth(token))
    if action == "update_name":
        return c.patch(f"/communities/{slug}", json={"name": "New Name"}, headers=auth(token))
    if action == "update_visibility":
        return c.patch(
            f"/communities/{slug}", json={"visibility": "private"}, headers=auth(token)
        )
    if action == "delete":
        return c.delete(f"/communities/{slug}", headers=auth(token))
    if action == "join_public":
        return c.post(f"/communities/{slug}/join", headers=auth(token))
    if action == "leave":
        return c.post(f"/communities/{slug}/leave", headers=auth(token))
    if action == "list_members":
        return c.get(f"/communities/{slug}/members", headers=auth(token))
    if action == "change_role":
        return c.patch(
            f"/communities/{slug}/members/member/role",
            json={"role": "admin"},
            headers=auth(token),
        )
    if action == "remove_member":
        return c.delete(f"/communities/{slug}/members/member", headers=auth(token))
    if action == "transfer_ownership":
        return c.post(
            f"/communities/{slug}/transfer-ownership",
            json={"username": "member"},
            headers=auth(token),
        )
    if action == "create_invite":
        return c.post(f"/communities/{slug}/invites", json={}, headers=auth(token))
    if action == "list_invites":
        return c.get(f"/communities/{slug}/invites", headers=auth(token))
    if action == "revoke_invite":
        inv = c.post(f"/communities/{slug}/invites", json={}, headers=auth(ctx["owner"]))
        assert inv.status_code == 201
        return c.delete(f"/communities/{slug}/invites/{inv.json()['id']}", headers=auth(token))
    if action == "accept_invite":
        inv = c.post(f"/communities/{slug}/invites", json={}, headers=auth(ctx["owner"]))
        assert inv.status_code == 201
        return c.post("/invites/accept", json={"code": inv.json()["code"]}, headers=auth(token))
    raise AssertionError(action)


@pytest.mark.parametrize(
    "action,non_member,member,admin,owner", MATRIX, ids=[m[0] for m in MATRIX]
)
@pytest.mark.parametrize("role", ["non_member", "member", "admin", "owner"])
def test_permission_matrix(perm_env, action, non_member, member, admin, owner, role):
    ctx_client, tokens = perm_env
    slug = f"mx-{re.sub('[^a-z0-9]+', '-', action.lower())}-{role[:2]}"
    ctx = _setup(ctx_client, tokens, slug)
    expected = {"non_member": non_member, "member": member, "admin": admin, "owner": owner}[role]
    resp = _call(ctx_client, action, role, ctx)
    assert resp.status_code == expected, (action, role, resp.status_code, resp.text)
