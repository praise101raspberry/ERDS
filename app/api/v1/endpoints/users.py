from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.auth.security import hash_password
from app.dependencies.database import get_db
from app.models.user import User
from app.schemas.user import PasswordReset, UserCreate, UserResponse

router = APIRouter(dependencies=[Depends(require_admin)])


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
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    user.hashed_password = hash_password(data.password)
    db.commit()
