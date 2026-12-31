from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.auth.security import hash_password
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.user import PasswordReset, RoleChange, UserCreate, UserResponse
from app.services import live

router = APIRouter(dependencies=[Depends(require_admin)])


def find_user(user_id: int, db: Session) -> User:
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    return user


@router.get("/users", response_model=list[UserResponse])
def list_users(db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id).all()


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    conflict = HTTPException(
        status_code=409,
        detail="Username or email already exists"
    )

    existing = (
        db.query(User)
        .filter(or_(User.username == user.username, User.email == user.email))
        .first()
    )

    if existing:
        raise conflict

    db_user = User(
        username=user.username,
        email=user.email,
        hashed_password=hash_password(user.password),
        role=user.role.value,
    )

    db.add(db_user)

    try:
        db.commit()
    except IntegrityError:
        # Another request created the same user since the check above
        db.rollback()
        raise conflict

    db.refresh(db_user)

    return db_user


@router.put("/users/{user_id}/password", status_code=204)
def reset_password(
    user_id: int,
    data: PasswordReset,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Set a new password, which also ends every login of this user."""

    user = find_user(user_id, db)
    user.hashed_password = hash_password(data.password)
    db.commit()

    background.add_task(live.end_sessions, user.username)


@router.put("/users/{user_id}/role", response_model=UserResponse)
def change_role(
    user_id: int,
    data: RoleChange,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = find_user(user_id, db)

    # Also guarantees that there is always at least one admin
    if user.id == admin.id:
        raise HTTPException(
            status_code=409, detail="You cannot change your own role"
        )

    user.role = data.role.value
    db.commit()

    return user
