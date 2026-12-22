from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.settings import ACCESS_TOKEN_MINUTES, JWT_ALGORITHM, JWT_SECRET_KEY


# argon2id with pwdlib's recommended parameters.
_password_hash = PasswordHash.recommended()

# Verified against when the email is unknown, so a login attempt takes
# the same time whether or not the account exists.
_DUMMY_HASH = _password_hash.hash("argumind-timing-equaliser")


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:

    if password_hash is None:
        _password_hash.verify(password, _DUMMY_HASH)
        return False

    return _password_hash.verify(password, password_hash)


def create_access_token(user_id: str) -> tuple[str, int]:
    """Returns (token, lifetime in seconds)."""

    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=ACCESS_TOKEN_MINUTES)

    token = jwt.encode(
        {
            "sub": user_id,
            "iat": now,
            "exp": now + lifetime,
            "type": "access",
        },
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )

    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> str | None:
    """The user id, or None if the token is invalid or expired."""

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError:
        return None

    if payload.get("type") != "access":
        return None

    return payload["sub"]
