from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, PermissionDeniedError
from app.core.roles import Role, at_least
from app.models.community import Community
from app.models.membership import Membership
from app.models.user import User


def get_membership(db: Session, user_id: int, community_id: int) -> Membership | None:
    return db.get(Membership, {"user_id": user_id, "community_id": community_id})


def require_role(
    db: Session, user: User, community: Community, minimum: Role
) -> Membership:
    membership = get_membership(db, user.id, community.id)
    if membership is None or not at_least(membership.role, minimum):
        raise PermissionDeniedError()
    return membership


def get_visible_community(db: Session, slug: str, user: User) -> Community:
    community = db.scalar(select(Community).where(Community.slug == slug.lower().strip()))
    if community is None:
        raise NotFoundError("Community not found")
    if community.visibility == "private":
        membership = get_membership(db, user.id, community.id)
        if membership is None:
            # Identical response for nonexistent and hidden private communities.
            raise NotFoundError("Community not found")
    return community
