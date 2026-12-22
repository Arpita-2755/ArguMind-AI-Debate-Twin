from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.deps import CurrentUser
from app.schemas.auth import RegisterRequest, TokenResponse, UserOut
from app.security import create_access_token, hash_password, verify_password
from db.repositories.user_repository import (
    EmailAlreadyRegistered,
    UserRepository,
)


router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user) -> TokenResponse:

    token, expires_in = create_access_token(user.id)

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(body: RegisterRequest) -> TokenResponse:
    """Create an account and return a token, so the user is signed in."""

    try:
        user = UserRepository.create(
            email=body.email,
            password_hash=hash_password(body.password),
            display_name=body.display_name,
        )
    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenResponse:
    """OAuth2 password form: `username` is the email address."""

    user = UserRepository.get_by_email(form.username)

    if not verify_password(form.password, user.password_hash if user else None):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            # Same message either way: don't reveal which emails exist.
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut.model_validate(user)
