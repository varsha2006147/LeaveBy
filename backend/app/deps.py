"""Shared FastAPI dependencies.

TEMPORARY AUTH: the caller identifies themselves with an `X-User-Id` header.
This is NOT secure — anyone can claim any id. It exists so we can build and
test everything else first. It gets replaced by real auth (phone OTP + JWT)
in a later stage, and because every route depends on `get_current_user`,
that swap happens in this one file.
"""
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(
    db: DbSession,
    x_user_id: Annotated[int, Header()],
) -> User:
    user = db.get(User, x_user_id)
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
