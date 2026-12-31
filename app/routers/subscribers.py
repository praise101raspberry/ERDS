from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import require_dispatcher
from app.dependencies.database import get_db
from app.models.subscriber import Subscriber
from app.models.user import Role, User
from app.schemas.subscriber import SubscriberData, SubscriberResponse
from app.services.live import announce_changes

router = APIRouter(
    prefix="/subscribers",
    tags=["Subscribers"],
    dependencies=[Depends(require_dispatcher), Depends(announce_changes)],
)


def save(subscriber: Subscriber, data: SubscriberData, db: Session) -> Subscriber:
    user = None

    if data.username:
        user = (
            db.query(User)
            .filter(
                User.username == data.username, User.role == Role.SUBSCRIBER.value
            )
            .first()
        )

        if user is None:
            raise HTTPException(status_code=404, detail="Subscriber login not found")

    for field, value in data.model_dump(exclude={"username"}).items():
        setattr(subscriber, field, value)

    subscriber.user = user
    db.add(subscriber)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="That login account belongs to another subscriber"
        )

    return subscriber


@router.get("/", response_model=list[SubscriberResponse])
def list_subscribers(db: Session = Depends(get_db)):
    return (
        db.query(Subscriber)
        .options(selectinload(Subscriber.user))
        .order_by(Subscriber.full_name)
        .all()
    )


@router.get("/available-logins", response_model=list[str])
def list_available_logins(db: Session = Depends(get_db)):
    """Usernames of subscriber accounts that no subscriber is using yet."""

    users = (
        db.query(User)
        .outerjoin(Subscriber, Subscriber.user_id == User.id)
        .filter(User.role == Role.SUBSCRIBER.value, Subscriber.id.is_(None))
        .order_by(User.username)
    )

    return [user.username for user in users]


@router.post("/", response_model=SubscriberResponse, status_code=201)
def create_subscriber(data: SubscriberData, db: Session = Depends(get_db)):
    return save(Subscriber(), data, db)


@router.put("/{subscriber_id}", response_model=SubscriberResponse)
def update_subscriber(
    subscriber_id: int, data: SubscriberData, db: Session = Depends(get_db)
):
    subscriber = db.get(Subscriber, subscriber_id)

    if subscriber is None:
        raise HTTPException(status_code=404, detail="Subscriber not found")

    return save(subscriber, data, db)
