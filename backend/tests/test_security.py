from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import get_settings
from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


def test_password_hashing_and_verification():
    hashed = hash_password("password123")
    assert hashed != "password123"
    assert hashed != hash_password("password123")
    assert verify_password("password123", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_verify_password_malformed_hash_returns_false():
    assert verify_password("password123", "not-a-bcrypt-hash") is False


def test_dummy_hash_is_valid_bcrypt_hash():
    assert DUMMY_HASH.startswith("$2")
    assert verify_password("dummy-password-for-timing", DUMMY_HASH) is True


def test_access_token_round_trip():
    token = create_access_token(42)
    settings = get_settings()
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    assert payload["sub"] == "42"
    assert payload["type"] == "access"


def test_decode_rejects_wrong_type():
    settings = get_settings()
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": "1",
            "type": "refresh",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )
    from app.core.security import decode_access_token

    assert decode_access_token(token) is None


def test_hash_refresh_token_is_sha256_hex():
    token = "sample-token"
    hashed = hash_refresh_token(token)
    assert len(hashed) == 64
    assert hashed == hash_refresh_token(token)
    assert hashed != hash_refresh_token("other-token")
