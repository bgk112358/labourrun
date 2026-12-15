from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_jwt_roundtrip() -> None:
    token = create_access_token("10001", token_type="user", expires_minutes=5)
    payload = decode_token(token)
    assert payload["sub"] == "10001"
    assert payload["type"] == "user"


def test_password_hash() -> None:
    password_hash = hash_password("secret123")
    assert verify_password("secret123", password_hash)
    assert not verify_password("wrong-password", password_hash)
