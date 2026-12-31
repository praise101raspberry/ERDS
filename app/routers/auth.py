import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, get_token_payload
from app.auth.jwt_handler import create_access_token
from app.auth.security import hash_password, password_mark, verify_password
from app.dependencies.database import get_db
from app.models.user import Role, User
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import PasswordChange, UserResponse
from app.services import live, login_limiter

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# A login can be extended for one long shift, then the password is needed again
MAX_LOGIN_SECONDS = 12 * 60 * 60

# Nobody should have to type a password in an emergency, so subscribers stay
# logged in. Resetting their password ends the login at once.
SUBSCRIBER_TOKEN_MINUTES = 60 * 24 * 60
SUBSCRIBER_MAX_LOGIN_SECONDS = 365 * 24 * 60 * 60


def is_subscriber(user: User) -> bool:
    return user.role == Role.SUBSCRIBER.value


def issue_token(user: User, login_at: float) -> dict:
    token = create_access_token(
        {
            "sub": user.username,
            "login_at": login_at,
            "password_mark": password_mark(user.hashed_password),
            "role": user.role,
        },
        SUBSCRIBER_TOKEN_MINUTES if is_subscriber(user) else None,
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

    longest = (
        SUBSCRIBER_MAX_LOGIN_SECONDS if is_subscriber(user) else MAX_LOGIN_SECONDS
    )

    if time.time() - login_at > longest:
        raise HTTPException(status_code=401, detail="Please log in")

    return issue_token(user, login_at)


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.put("/password", response_model=TokenResponse)
def change_password(
    data: PasswordChange,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ends every login of this user, and returns a new one for the caller."""

    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(
            status_code=400,
            detail="The current password is not correct"
        )

    user.hashed_password = hash_password(data.new_password)
    db.commit()

    background.add_task(live.end_sessions, user.username)

    return issue_token(user, time.time())
