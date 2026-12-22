"""
API auth: register, login, me, token checks, health.

Real FastAPI app and PostgreSQL; test users are deleted at the end.
Run: python -m tests.test_api_auth
"""

from datetime import datetime, timedelta, timezone

import jwt
from fastapi.testclient import TestClient

from app.main import app
from app.security import create_access_token
from app.settings import JWT_ALGORITHM, JWT_SECRET_KEY
from db.database import SessionLocal
from db.models.user import UserModel
from tests.api_helpers import (
    PASSWORD,
    auth_header,
    delete_test_users,
    new_email,
    register,
)


client = TestClient(app)


def login(email, password):
    return client.post(
        "/api/v1/auth/login",
        data={"username": email, "password": password},
    )


def test_health():

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_register_returns_token_and_hashes_password():

    email = new_email()

    body = register(client, email.upper())  # stored lower-cased

    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == email
    assert "password" not in str(body["user"])

    with SessionLocal() as session:
        stored = session.get(UserModel, body["user"]["id"])
        assert stored.password_hash.startswith("$argon2id$")
        assert PASSWORD not in stored.password_hash

    me = client.get("/api/v1/auth/me", headers=auth_header(body))

    assert me.status_code == 200
    assert me.json()["email"] == email


def test_register_validation_and_duplicates():

    email = new_email()
    register(client, email)

    duplicate = client.post(
        "/api/v1/auth/register",
        json={"email": email.title(), "password": PASSWORD, "display_name": "X"},
    )
    assert duplicate.status_code == 409

    for bad in (
        {"email": "not-an-email", "password": PASSWORD, "display_name": "X"},
        {"email": new_email(), "password": "short", "display_name": "X"},
        {"email": new_email(), "password": PASSWORD, "display_name": ""},
        {"email": new_email(), "password": "x" * 129, "display_name": "X"},
    ):
        assert client.post("/api/v1/auth/register", json=bad).status_code == 422


def test_login():

    email = new_email()
    register(client, email)

    ok = login(email, PASSWORD)
    assert ok.status_code == 200
    assert client.get("/api/v1/auth/me", headers=auth_header(ok.json())).status_code == 200

    wrong_password = login(email, "wrong password!")
    unknown_email = login(new_email(), PASSWORD)

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    # Same message, so the API doesn't reveal which emails exist.
    assert wrong_password.json() == unknown_email.json()


def test_token_checks():

    user = register(client)
    user_id = user["user"]["id"]

    def me_with(token):
        return client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        ).status_code

    assert client.get("/api/v1/auth/me").status_code == 401
    assert me_with("garbage") == 401

    now = datetime.now(timezone.utc)

    expired = jwt.encode(
        {"sub": user_id, "exp": now - timedelta(minutes=1), "type": "access"},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )
    assert me_with(expired) == 401

    forged = jwt.encode(
        {"sub": user_id, "exp": now + timedelta(hours=1), "type": "access"},
        "someone-elses-secret-that-is-long-enough-to-sign", algorithm=JWT_ALGORITHM,
    )
    assert me_with(forged) == 401

    wrong_type = jwt.encode(
        {"sub": user_id, "exp": now + timedelta(hours=1), "type": "refresh"},
        JWT_SECRET_KEY, algorithm=JWT_ALGORITHM,
    )
    assert me_with(wrong_type) == 401

    unsigned = jwt.encode(
        {"sub": user_id, "exp": now + timedelta(hours=1), "type": "access"},
        None, algorithm="none",
    )
    assert me_with(unsigned) == 401

    # Valid token for a user that no longer exists.
    ghost_token, _ = create_access_token("no-such-user")
    assert me_with(ghost_token) == 401


if __name__ == "__main__":

    print("=" * 50)
    print("     API AUTH TESTS")
    print("=" * 50)

    try:
        test_health()
        print("✅ Health check reaches the database")

        test_register_returns_token_and_hashes_password()
        print("✅ Register: token returned, password stored as argon2id")

        test_register_validation_and_duplicates()
        print("✅ Register: validation and duplicate emails (409)")

        test_login()
        print("✅ Login: success, and the same 401 for wrong password or email")

        test_token_checks()
        print("✅ Tokens: missing, garbage, expired, forged, wrong type, unsigned, ghost user")

    finally:
        delete_test_users()

    print("\n" + "=" * 50)
    print("✅ ALL API AUTH TESTS PASSED")
    print("=" * 50)
