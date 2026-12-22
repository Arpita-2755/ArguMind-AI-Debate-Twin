from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.security import decode_access_token
from app.settings import API_PREFIX
from db.models.user import UserModel
from db.repositories.user_repository import UserRepository


oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{API_PREFIX}/auth/login")


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> UserModel:

    unauthorised = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = decode_access_token(token)

    if user_id is None:
        raise unauthorised

    user = UserRepository.get_by_id(user_id)

    # The account may have been deleted after the token was issued.
    if user is None:
        raise unauthorised

    return user


CurrentUser = Annotated[UserModel, Depends(get_current_user)]
