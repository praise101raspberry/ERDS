import hashlib
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, get_token_payload
from app.auth.jwt_handler import create_access_token
from app.auth.security import hash_password, verify_password
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import PasswordChange, UserResponse
from app.services import login_limiter

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# A login can be extended for one long shift, then the password is needed again
MAX_LOGIN_SECONDS = 12 * 60 * 60


def password_mark(user: User) -> str:
    """Changes with the password, so a reset stops old logins being extended."""

    return hashlib.sha256(user.hashed_password.encode()).hexdigest()[:16]


def issue_token(user: User, login_at: float) -> dict:
    token = create_access_token(
        {
            "sub": user.username,
            "login_at": login_at,
            "password_mark": password_mark(user),
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.post("/login", response_model=TokenResponse)
def login(
    credentials: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    host = request.client.host if request.client else ""
    login_limiter.check(host, credentials.username)

    user = (
        db.query(User)
        .filter(User.username == credentials.username)
        .first()
    )

    if not user or not verify_password(
        credentials.password,
        user.hashed_password
    ):
        login_limiter.record_failure(host, credentials.username)

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    login_limiter.reset(host, credentials.username)

    return issue_token(user, time.time())


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: dict = Depends(get_token_payload),
    user: User = Depends(get_current_user),
):
    """Swap a token that is still valid for a new one, to stay logged in."""

    login_at = payload.get("login_at", 0)

    if (
        time.time() - login_at > MAX_LOGIN_SECONDS
        or payload.get("password_mark") != password_mark(user)
    ):
        raise HTTPException(status_code=401, detail="Please log in")

    return issue_token(user, login_at)


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.put("/password", status_code=204)
def change_password(
    data: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(
            status_code=400,
            detail="The current password is not correct"
        )

    user.hashed_password = hash_password(data.new_password)
    db.commit()
