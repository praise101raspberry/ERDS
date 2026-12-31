from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.jwt_handler import verify_access_token
from app.auth.security import password_mark
from app.dependencies.database import get_db
from app.models.user import Role, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict | None:
    return verify_access_token(credentials.credentials) if credentials else None


def find_token_user(payload: dict | None, db: Session) -> User | None:
    """The user a token belongs to, unless their password changed since."""

    username = payload.get("sub") if payload else None

    if not username:
        return None

    user = db.query(User).filter(User.username == username).first()

    if user is None:
        return None

    if payload.get("password_mark") != password_mark(user.hashed_password):
        return None

    # Subscriber logins last for weeks, so they end if the account becomes more
    if payload.get("role") == Role.SUBSCRIBER.value != user.role:
        return None

    return user


def get_current_user(
    payload: dict | None = Depends(get_token_payload),
    db: Session = Depends(get_db),
) -> User:
    """Return the user the token belongs to, or respond with 401."""

    user = find_token_user(payload, db)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Please log in",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def require_roles(*roles: Role):
    """Build a dependency that only lets the given roles through."""

    allowed = {role.value for role in roles}

    def check_role(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to do this",
            )

        return user

    return check_role


require_admin = require_roles(Role.ADMIN)
DISPATCHER_ROLES = (Role.ADMIN, Role.DISPATCHER)
require_dispatcher = require_roles(*DISPATCHER_ROLES)
