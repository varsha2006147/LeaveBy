from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import CurrentUser, DbSession
from app.models import User
from app.schemas import SessionRequest, UserCreate, UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(body: UserCreate, db: DbSession):
    if db.scalar(select(User).where(User.phone == body.phone)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Phone already registered")
    user = User(**body.model_dump())
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.post("/session", response_model=UserOut)
def sign_in(body: SessionRequest, db: DbSession):
    """DEV-ONLY sign-in: look a user up by phone number, no password or OTP.
    Same caveat as X-User-Id in deps.py: replaced by phone OTP + JWT in a later stage."""
    user = db.scalar(select(User).where(User.phone == body.phone))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No account with that number yet")
    return user
