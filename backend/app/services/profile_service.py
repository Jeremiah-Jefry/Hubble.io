from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.profile import Profile
from app.models.user import User
from app.schemas.profile import ProfileUpdate


# Without eager loading, iterating over N profiles and accessing profile.user
# triggers N extra SELECTs (the N+1 query problem). joinedload fetches the
# related User in the same SQL statement so each request uses one query.
def get_profile_by_username(db: Session, username: str) -> Profile | None:
    stmt = (
        select(Profile)
        .join(User, Profile.user_id == User.id)
        .options(joinedload(Profile.user))
        .where(User.username == username.strip().lower(), User.is_active.is_(True))
    )
    return db.scalar(stmt)


def get_profile_by_user(db: Session, user: User) -> Profile | None:
    stmt = select(User).options(joinedload(User.profile)).where(User.id == user.id)
    loaded = db.scalar(stmt)
    return loaded.profile if loaded else None


def update_profile(db: Session, user: User, data: ProfileUpdate) -> Profile:
    stmt = select(User).options(joinedload(User.profile)).where(User.id == user.id)
    loaded = db.scalar(stmt)
    profile = loaded.profile
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.add(profile)
    db.commit()
    fresh = db.scalar(select(User).options(joinedload(User.profile)).where(User.id == user.id))
    fresh.profile.user = fresh
    return fresh.profile
