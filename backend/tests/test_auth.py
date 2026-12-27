from datetime import UTC, datetime, timedelta

import jwt
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.types import utcnow
from app.models.refresh_token import RefreshToken
from app.models.user import User

REGISTER = "/auth/register"
LOGIN = "/auth/login"
REFRESH = "/auth/refresh"
LOGOUT = "/auth/logout"
ME = "/users/me"


def register(client, username="Alice", email="Alice@Example.com", password="password123"):
    test_client, _ = client
    return test_client.post(
        REGISTER,
        json={"username": username, "email": email, "password": password},
    )


def login(client, username, password="password123"):
    test_client, _ = client
    return test_client.post(LOGIN, data={"username": username, "password": password})


def test_register_success(client):
    response = register(client)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "alice"
    assert body["email"] == "alice@example.com"
    assert "id" in body
    assert body["created_at"].endswith("Z") or body["created_at"].endswith("+00:00")
    assert "password" not in body
    assert "password_hash" not in body


def test_register_stores_lowercase(client):
    _, SessionLocal = client
    assert register(client).status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User))
        assert user.username == "alice"
        assert user.email == "alice@example.com"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        (
            {"username": "alice", "email": "a@example.com"},
            {"username": "alice", "email": "b@example.com"},
        ),
        (
            {"username": "Alice", "email": "a@example.com"},
            {"username": "alice", "email": "b@example.com"},
        ),
        (
            {"username": "alice", "email": "a@example.com"},
            {"username": "bob", "email": "A@EXAMPLE.COM"},
        ),
    ],
)
def test_register_duplicates_conflict(client, first, second):
    test_client, _ = client
    payload = {"password": "password123"}
    assert test_client.post(REGISTER, json={**first, **payload}).status_code == 201
    response = test_client.post(REGISTER, json={**second, **payload})
    assert response.status_code == 409
    assert response.json() == {"detail": "Username or email already taken"}


@pytest.mark.parametrize("username", ["ab", "a-b", "bad name", "a" * 31, "user@example"])
def test_register_invalid_username(client, username):
    response = register(client, username=username)
    assert response.status_code == 422


@pytest.mark.parametrize("password", ["short7", "a" * 73, "é" * 37, "é" * 36 + "a"])
def test_register_invalid_password(client, password):
    response = register(client, password=password)
    assert response.status_code == 422


def test_register_valid_multibyte_password_under_72_bytes(client):
    assert register(client, password="é" * 36).status_code == 201


@pytest.mark.parametrize("email", ["not-an-email", "user@", "@example.com"])
def test_register_invalid_email(client, email):
    response = register(client, email=email)
    assert response.status_code == 422


def test_login_by_username(client):
    assert register(client).status_code == 201
    response = login(client, "alice")
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 900
    assert body["access_token"]
    assert body["refresh_token"]


def test_login_by_email(client):
    assert register(client).status_code == 201
    response = login(client, "ALICE@EXAMPLE.COM")
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_wrong_password_and_unknown_user_identical(client):
    assert register(client).status_code == 201
    wrong_password = login(client, "alice", password="wrong-password")
    unknown_user = login(client, "nobody", password="password123")
    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json() == unknown_user.json() == {
        "detail": "Incorrect username or password"
    }


def test_login_inactive_user(client):
    _, SessionLocal = client
    assert register(client).status_code == 201
    with SessionLocal() as db:
        user = db.scalar(select(User))
        user.is_active = False
        db.commit()
    response = login(client, "alice")
    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect username or password"}


def test_me_with_valid_token(client):
    test_client, _ = client
    assert register(client).status_code == 201
    token = login(client, "alice").json()["access_token"]
    response = test_client.get(ME, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "alice"
    assert body["email"] == "alice@example.com"
    assert "password_hash" not in body


@pytest.mark.parametrize("auth_header", [None, "Bearer malformed", "Bearer a.b.c"])
def test_me_rejects_missing_or_malformed_token(client, auth_header):
    test_client, _ = client
    headers = {"Authorization": auth_header} if auth_header else {}
    response = test_client.get(ME, headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_rejects_tampered_token(client):
    test_client, _ = client
    assert register(client).status_code == 201
    token = login(client, "alice").json()["access_token"]
    parts = token.split(".")
    tampered = f"{parts[0]}.{parts[1]}.{parts[2][:-4]}xxxx"
    response = test_client.get(ME, headers={"Authorization": f"Bearer {tampered}"})
    assert response.status_code == 401


def test_me_rejects_expired_token(client):
    test_client, _ = client
    assert register(client).status_code == 201
    settings = get_settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": "1",
            "type": "access",
            "iat": now - timedelta(minutes=30),
            "exp": now - timedelta(minutes=15),
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    response = test_client.get(ME, headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401


def test_me_rejects_refresh_token_and_non_access_type(client):
    test_client, _ = client
    assert register(client).status_code == 201
    tokens = login(client, "alice").json()
    response = test_client.get(
        ME, headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert response.status_code == 401

    settings = get_settings()
    now = datetime.now(UTC)
    other_type = jwt.encode(
        {"sub": "1", "type": "other", "iat": now, "exp": now + timedelta(minutes=15)},
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    response = test_client.get(
        ME, headers={"Authorization": f"Bearer {other_type}"}
    )
    assert response.status_code == 401


def test_refresh_rotation(client):
    test_client, _ = client
    assert register(client).status_code == 201
    first = login(client, "alice").json()
    second = test_client.post(REFRESH, json={"refresh_token": first["refresh_token"]})
    assert second.status_code == 200
    assert second.json()["access_token"]
    assert second.json()["refresh_token"] != first["refresh_token"]

    reuse = test_client.post(REFRESH, json={"refresh_token": first["refresh_token"]})
    assert reuse.status_code == 401


def test_refresh_reuse_revokes_all_user_tokens(client):
    test_client, SessionLocal = client
    assert register(client).status_code == 201
    first = login(client, "alice").json()
    second = login(client, "alice").json()
    rotated = test_client.post(REFRESH, json={"refresh_token": first["refresh_token"]})
    assert rotated.status_code == 200

    reuse = test_client.post(REFRESH, json={"refresh_token": first["refresh_token"]})
    assert reuse.status_code == 401

    with SessionLocal() as db:
        active = db.scalars(select(RefreshToken).where(RefreshToken.revoked_at.is_(None))).all()
        assert active == []

    for token in (rotated.json()["refresh_token"], second["refresh_token"]):
        response = test_client.post(REFRESH, json={"refresh_token": token})
        assert response.status_code == 401


def test_refresh_expired_token(client):
    test_client, SessionLocal = client
    assert register(client).status_code == 201
    raw = login(client, "alice").json()["refresh_token"]
    from app.core.security import hash_refresh_token

    with SessionLocal() as db:
        row = db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw))
        )
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    response = test_client.post(REFRESH, json={"refresh_token": raw})
    assert response.status_code == 401


def test_refresh_unknown_token(client):
    test_client, _ = client
    response = test_client.post(REFRESH, json={"refresh_token": "does-not-exist"})
    assert response.status_code == 401


def test_logout_and_idempotency(client):
    test_client, _ = client
    assert register(client).status_code == 201
    raw = login(client, "alice").json()["refresh_token"]
    assert test_client.post(LOGOUT, json={"refresh_token": raw}).status_code == 204
    assert test_client.post(LOGOUT, json={"refresh_token": raw}).status_code == 204
    assert test_client.post(REFRESH, json={"refresh_token": raw}).status_code == 401


def test_two_users_same_password_have_different_hashes(client):
    _, SessionLocal = client
    assert register(client, username="alice", email="a@example.com").status_code == 201
    assert register(client, username="bob", email="b@example.com").status_code == 201
    with SessionLocal() as db:
        users = db.scalars(select(User).order_by(User.id)).all()
        assert users[0].password_hash != users[1].password_hash
