from datetime import datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text

from app.models.profile import Profile
from app.models.user import User

PUBLIC_KEYS = {
    "username",
    "display_name",
    "headline",
    "bio",
    "location",
    "website",
    "avatar_url",
    "member_since",
    "updated_at",
}


def register(c, username, email):
    response = c.post(
        "/auth/register",
        json={"username": username, "email": email, "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()


def login(c, username):
    response = c.post(
        "/auth/login", data={"username": username, "password": "password123"}
    )
    assert response.status_code == 200
    return response.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def parse_utc(value):
    parsed = datetime.fromisoformat(value)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset().total_seconds() == 0
    return parsed


def test_register_creates_profile_with_lowercase_display_name(client):
    test_client, SessionLocal = client
    register(test_client, "Alice", "alice@example.com")
    with SessionLocal() as db:
        profile = db.scalar(select(Profile))
        assert profile is not None
        assert profile.display_name == "alice"
        assert profile.headline is None
        assert profile.bio is None
        assert profile.location is None
        assert profile.website is None
        assert profile.avatar_url is None


def test_get_profile_of_other_user_case_insensitive(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    register(test_client, "bob", "bob@example.com")
    bob_token = login(test_client, "bob")["access_token"]
    response = test_client.get("/profiles/ALICE", headers=auth(bob_token))
    assert response.status_code == 200
    assert response.json()["username"] == "alice"
    assert response.json()["display_name"] == "alice"


def test_get_profile_unknown_and_inactive_404(client):
    test_client, SessionLocal = client
    register(test_client, "alice", "alice@example.com")
    register(test_client, "bob", "bob@example.com")
    bob_token = login(test_client, "bob")["access_token"]
    response = test_client.get("/profiles/nobody", headers=auth(bob_token))
    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not found"}
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "alice"))
        user.is_active = False
        db.commit()
    response = test_client.get("/profiles/alice", headers=auth(bob_token))
    assert response.status_code == 404
    assert response.json() == {"detail": "Profile not found"}


def test_get_profile_requires_login(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    assert test_client.get("/profiles/alice").status_code == 401


def test_public_profile_never_exposes_email_or_auth_data(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    for path in ("/profiles/alice", "/users/me/profile"):
        response = test_client.get(path, headers=auth(token))
        assert response.status_code == 200
        body = response.json()
        assert set(body.keys()) == PUBLIC_KEYS
        assert "email" not in body
        assert "password_hash" not in body
        assert token not in str(body)


def test_patch_one_field_leaves_others_untouched(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    response = test_client.patch(
        "/users/me/profile", headers=auth(token), json={"headline": "Hello world"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["headline"] == "Hello world"
    assert body["display_name"] == "alice"
    assert body["bio"] is None
    assert body["location"] is None
    assert body["website"] is None


def test_patch_multiple_fields(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    response = test_client.patch(
        "/users/me/profile",
        headers=auth(token),
        json={
            "display_name": "  Alice Smith  ",
            "headline": " Builder ",
            "bio": "I like communities",
            "location": "Berlin",
            "website": " https://example.com ",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["display_name"] == "Alice Smith"
    assert body["headline"] == "Builder"
    assert body["bio"] == "I like communities"
    assert body["location"] == "Berlin"
    assert body["website"] == "https://example.com"


def test_patch_clears_fields_with_null_and_whitespace(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    assert (
        test_client.patch(
            "/users/me/profile",
            headers=auth(token),
            json={
                "headline": "Headline",
                "bio": "Bio",
                "location": "Paris",
                "website": "https://example.com",
            },
        ).status_code
        == 200
    )
    response = test_client.patch(
        "/users/me/profile",
        headers=auth(token),
        json={
            "headline": None,
            "bio": "   ",
            "location": "",
            "website": "  ",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["headline"] is None
    assert body["bio"] is None
    assert body["location"] is None
    assert body["website"] is None


@pytest.mark.parametrize("payload", [{"display_name": None}, {"display_name": "a" * 51}])
def test_patch_invalid_display_name_422(client, payload):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    assert (
        test_client.patch("/users/me/profile", headers=auth(token), json=payload).status_code
        == 422
    )


@pytest.mark.parametrize(
    "website",
    ["javascript:alert(1)", "ftp://x", "http://", "example.com", "https://" + "a" * 200],
)
def test_patch_invalid_website_422(client, website):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    response = test_client.patch(
        "/users/me/profile", headers=auth(token), json={"website": website}
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "newname"},
        {"email": "new@example.com"},
        {"is_active": False},
        {"avatar_url": "https://example.com/a.png"},
        {"user_id": 2},
    ],
)
def test_patch_rejects_unknown_fields_422(client, payload):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    assert (
        test_client.patch("/users/me/profile", headers=auth(token), json=payload).status_code
        == 422
    )


def test_profile_routes_require_login(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    assert test_client.get("/users/me/profile").status_code == 401
    assert (
        test_client.patch(
            "/users/me/profile", json={"headline": "no token"}
        ).status_code
        == 401
    )


def test_patch_only_affects_caller(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    register(test_client, "bob", "bob@example.com")
    alice_token = login(test_client, "alice")["access_token"]
    bob_token = login(test_client, "bob")["access_token"]
    assert (
        test_client.patch(
            "/users/me/profile", headers=auth(alice_token), json={"bio": "Alice bio"}
        ).status_code
        == 200
    )
    bob_profile = test_client.get("/users/me/profile", headers=auth(bob_token)).json()
    assert bob_profile["bio"] is None
    assert bob_profile["username"] == "bob"
    alice_profile = test_client.get("/profiles/alice", headers=auth(bob_token)).json()
    assert alice_profile["bio"] == "Alice bio"


def test_updated_at_changes_and_member_since_does_not(client):
    test_client, _ = client
    register(test_client, "alice", "alice@example.com")
    token = login(test_client, "alice")["access_token"]
    before = test_client.get("/users/me/profile", headers=auth(token)).json()
    member_since = parse_utc(before["member_since"])
    updated_at = parse_utc(before["updated_at"])
    response = test_client.patch(
        "/users/me/profile", headers=auth(token), json={"location": "Tokyo"}
    )
    assert response.status_code == 200
    after = response.json()
    assert parse_utc(after["member_since"]) == member_since
    assert parse_utc(after["updated_at"]) > updated_at
    parse_utc(after["updated_at"])


def test_deleting_user_cascades_to_profile(client):
    test_client, SessionLocal = client
    register(test_client, "alice", "alice@example.com")
    with SessionLocal() as db:
        user = db.scalar(select(User))
        assert db.scalar(select(Profile)) is not None
        db.delete(user)
        db.commit()
        assert db.scalar(select(Profile)) is None


def test_data_migration_backfills_profiles_for_existing_users(tmp_path):
    backend_dir = Path(__file__).resolve().parents[1]
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "migrations"))
    connection = engine.connect()
    cfg.attributes["connection"] = connection
    try:
        command.upgrade(cfg, "d13cc0089f3d")
        connection.commit()
        connection.execute(
            text(
                "INSERT INTO users (username, email, password_hash, is_active, created_at) "
                "VALUES ('legacyuser', 'legacy@example.com', 'hash', 1, "
                "'2026-01-01T00:00:00+00:00')"
            )
        )
        connection.commit()

        command.upgrade(cfg, "head")
        connection.commit()
        rows = connection.execute(
            text("SELECT user_id, display_name, created_at, updated_at FROM profiles")
        ).fetchall()
        assert len(rows) == 1
        assert rows[0][0] == 1
        assert rows[0][1] == "legacyuser"
        assert rows[0][2] is not None and rows[0][3] is not None

        command.downgrade(cfg, "d13cc0089f3d")
        connection.commit()
        command.upgrade(cfg, "head")
        connection.commit()
        rows = connection.execute(text("SELECT display_name FROM profiles")).fetchall()
        assert rows == [("legacyuser",)]
    finally:
        connection.close()
        engine.dispose()
