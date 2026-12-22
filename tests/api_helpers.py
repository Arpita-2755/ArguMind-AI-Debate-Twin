"""Shared helpers for API tests: unique users and cleanup."""

from uuid import uuid4

from sqlalchemy import delete

from db.database import SessionLocal
from db.models.user import UserModel


TEST_EMAIL_DOMAIN = "example.test"

PASSWORD = "correct horse battery"


def new_email() -> str:
    return f"api-test-{uuid4()}@{TEST_EMAIL_DOMAIN}"


def register(client, email: str | None = None, password: str = PASSWORD) -> dict:
    """Register a user and return the token response."""

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email or new_email(),
            "password": password,
            "display_name": "Test User",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def auth_header(token_response: dict) -> dict:
    return {"Authorization": f"Bearer {token_response['access_token']}"}


def delete_test_users() -> int:
    """Removes every test user (their debates cascade)."""

    with SessionLocal() as session:

        result = session.execute(
            delete(UserModel).where(
                UserModel.email.like(f"%@{TEST_EMAIL_DOMAIN}")
            )
        )

        session.commit()

        return result.rowcount
