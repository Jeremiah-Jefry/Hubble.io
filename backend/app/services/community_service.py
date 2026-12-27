import secrets
from datetime import timedelta

from sqlalchemy import and_, case, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, NotFoundError, PermissionDeniedError
from app.core.roles import Role
from app.db.types import utcnow
from app.models.community import Community
from app.models.invite import Invite
from app.models.membership import Membership
from app.models.profile import Profile
from app.models.user import User
from app.schemas.community import (
    CommunityCreate,
    CommunityOut,
    CommunityUpdate,
    InviteCreate,
    InviteOut,
    MemberOut,
    RoleUpdate,
)
from app.services import permissions


def _community_out(
    community: Community, member_count: int, my_role: str | None
) -> CommunityOut:
    return CommunityOut(
        id=community.id,
        name=community.name,
        slug=community.slug,
        description=community.description,
        visibility=community.visibility,
        created_at=community.created_at,
        member_count=member_count,
        my_role=my_role,
    )


def _member_count(db: Session, community_id: int) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.community_id == community_id)
        )
        or 0
    )


def _my_role(db: Session, user_id: int, community_id: int) -> str | None:
    membership = permissions.get_membership(db, user_id, community_id)
    return membership.role if membership else None


def create_community(db: Session, user: User, data: CommunityCreate) -> CommunityOut:
    owned = db.scalar(
        select(func.count())
        .select_from(Membership)
        .where(Membership.user_id == user.id, Membership.role == Role.OWNER.value)
    )
    if int(owned or 0) >= 10:
        raise ConflictError("You can own at most 10 communities")

    community = Community(
        name=data.name,
        slug=data.slug,
        description=data.description,
        visibility=data.visibility,
        created_by=user.id,
    )
    membership = Membership(user_id=user.id, community=community, role=Role.OWNER.value)
    db.add(community)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Could be slug uniqueness (or a race on the owner-count check in theory).
        existing = db.scalar(select(Community).where(Community.slug == data.slug))
        if existing is not None:
            raise ConflictError("Slug already taken") from None
        raise
    db.refresh(community)
    return _community_out(community, member_count=1, my_role=Role.OWNER.value)


def list_public(
    db: Session, query: str | None, limit: int, offset: int
) -> tuple[list[CommunityOut], int]:
    filters = [Community.visibility == "public"]
    if query and query.strip():
        filters.append(func.lower(Community.name).contains(query.strip().lower()))

    count_stmt = select(func.count()).select_from(Community).where(*filters)
    total = int(db.scalar(count_stmt) or 0)

    # Single aggregate query for member counts (no per-community query / N+1).
    member_counts = (
        select(Membership.community_id, func.count().label("member_count"))
        .group_by(Membership.community_id)
        .subquery()
    )
    stmt = (
        select(Community, func.coalesce(member_counts.c.member_count, 0))
        .outerjoin(member_counts, member_counts.c.community_id == Community.id)
        .where(*filters)
        .order_by(Community.created_at.desc(), Community.id.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()
    items = [_community_out(community, int(count), None) for community, count in rows]
    return items, total


def list_mine(db: Session, user: User) -> list[CommunityOut]:
    member_counts = (
        select(Membership.community_id, func.count().label("member_count"))
        .group_by(Membership.community_id)
        .subquery()
    )
    stmt = (
        select(Community, Membership.role, func.coalesce(member_counts.c.member_count, 0))
        .join(Membership, Membership.community_id == Community.id)
        .outerjoin(member_counts, member_counts.c.community_id == Community.id)
        .where(Membership.user_id == user.id)
        .order_by(Community.created_at.desc(), Community.id.desc())
    )
    rows = db.execute(stmt).all()
    return [
        _community_out(community, int(count), role)
        for community, role, count in rows
    ]


def get_detail(db: Session, slug: str, user: User) -> CommunityOut:
    community = permissions.get_visible_community(db, slug, user)
    return _community_out(
        community, _member_count(db, community.id), _my_role(db, user.id, community.id)
    )


def update_community(
    db: Session, slug: str, user: User, data: CommunityUpdate
) -> CommunityOut:
    community = permissions.get_visible_community(db, slug, user)
    membership = permissions.require_role(db, user, community, Role.ADMIN)
    changes = data.model_dump(exclude_unset=True)
    if "visibility" in changes and membership.role != Role.OWNER.value:
        raise PermissionDeniedError()
    for field, value in changes.items():
        setattr(community, field, value)
    db.add(community)
    db.commit()
    db.refresh(community)
    return _community_out(
        community, _member_count(db, community.id), membership.role
    )


def delete_community(db: Session, slug: str, user: User) -> None:
    community = permissions.get_visible_community(db, slug, user)
    permissions.require_role(db, user, community, Role.OWNER)
    db.delete(community)
    db.commit()


def join_public(db: Session, slug: str, user: User) -> CommunityOut:
    community = db.scalar(select(Community).where(Community.slug == slug.lower().strip()))
    if community is None or community.visibility != "public":
        # Private communities return 404 to avoid leaking existence.
        raise NotFoundError("Community not found")
    existing = permissions.get_membership(db, user.id, community.id)
    if existing is not None:
        return _community_out(community, _member_count(db, community.id), existing.role)

    membership = Membership(user_id=user.id, community_id=community.id, role=Role.MEMBER.value)
    db.add(membership)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Idempotent under races: if another request inserted the membership, return it.
        existing = permissions.get_membership(db, user.id, community.id)
        if existing is not None:
            return _community_out(community, _member_count(db, community.id), existing.role)
        raise
    return _community_out(community, _member_count(db, community.id), Role.MEMBER.value)


def leave_community(db: Session, slug: str, user: User) -> None:
    community = permissions.get_visible_community(db, slug, user)
    membership = permissions.get_membership(db, user.id, community.id)
    if membership is None:
        raise NotFoundError("Community not found")
    if membership.role == Role.OWNER.value:
        raise ConflictError("Transfer ownership or delete the community first")
    db.delete(membership)
    db.commit()


def list_members(
    db: Session, slug: str, user: User, limit: int, offset: int
) -> tuple[list[MemberOut], int]:
    community = permissions.get_visible_community(db, slug, user)
    if community.visibility == "private":
        # get_visible_community already ensured membership for private, but be explicit.
        if permissions.get_membership(db, user.id, community.id) is None:
            raise NotFoundError("Community not found")

    total = int(
        db.scalar(
            select(func.count())
            .select_from(Membership)
            .where(Membership.community_id == community.id)
        )
        or 0
    )
    role_rank = case(
        (Membership.role == Role.OWNER.value, 3),
        (Membership.role == Role.ADMIN.value, 2),
        else_=1,
    )
    stmt = (
        select(Membership, User, Profile)
        .join(User, User.id == Membership.user_id)
        .join(Profile, Profile.user_id == User.id)
        .where(Membership.community_id == community.id)
        .order_by(role_rank.desc(), Membership.joined_at.asc(), User.id.asc())
        .limit(limit)
        .offset(offset)
    )
    rows = db.execute(stmt).all()
    items = [
        MemberOut(
            username=u.username,
            display_name=p.display_name,
            avatar_url=p.avatar_url,
            role=m.role,
            joined_at=m.joined_at,
        )
        for m, u, p in rows
    ]
    return items, total


def _get_member_by_username(
    db: Session, community_id: int, username: str
) -> tuple[Membership, User] | None:
    stmt = (
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(
            Membership.community_id == community_id,
            User.username == username.lower().strip(),
        )
    )
    row = db.execute(stmt).first()
    return (row[0], row[1]) if row else None


def change_role(
    db: Session, slug: str, actor: User, username: str, data: RoleUpdate
) -> MemberOut:
    community = permissions.get_visible_community(db, slug, actor)
    permissions.require_role(db, actor, community, Role.OWNER)
    target = _get_member_by_username(db, community.id, username)
    if target is None:
        raise NotFoundError("Member not found")
    membership, user = target
    if membership.role == Role.OWNER.value:
        raise ConflictError("Cannot change the owner's role")
    membership.role = data.role
    db.add(membership)
    db.commit()
    db.refresh(membership)
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    return MemberOut(
        username=user.username,
        display_name=profile.display_name,
        avatar_url=profile.avatar_url,
        role=membership.role,
        joined_at=membership.joined_at,
    )


def remove_member(db: Session, slug: str, actor: User, username: str) -> None:
    community = permissions.get_visible_community(db, slug, actor)
    actor_membership = permissions.require_role(db, actor, community, Role.ADMIN)
    target = _get_member_by_username(db, community.id, username)
    if target is None:
        raise NotFoundError("Member not found")
    membership, user = target
    if user.id == actor.id:
        raise ConflictError("You cannot remove yourself; use leave instead")
    if membership.role == Role.OWNER.value:
        raise PermissionDeniedError()
    if actor_membership.role == Role.ADMIN.value and membership.role != Role.MEMBER.value:
        raise PermissionDeniedError()
    db.delete(membership)
    db.commit()


def transfer_ownership(db: Session, slug: str, actor: User, target_username: str) -> None:
    community = permissions.get_visible_community(db, slug, actor)
    owner_membership = permissions.require_role(db, actor, community, Role.OWNER)
    target = _get_member_by_username(db, community.id, target_username)
    if target is None:
        raise NotFoundError("Member not found")
    target_membership, target_user = target
    if target_user.id == actor.id:
        raise ConflictError("You already own this community")
    # Exactly one owner invariant: in a single transaction demote current owner and
    # promote target. No window exists where there are zero or two owners.
    owner_membership.role = Role.ADMIN.value
    target_membership.role = Role.OWNER.value
    db.add(owner_membership)
    db.add(target_membership)
    db.commit()


def create_invite(db: Session, slug: str, user: User, data: InviteCreate) -> InviteOut:
    community = permissions.get_visible_community(db, slug, user)
    permissions.require_role(db, user, community, Role.ADMIN)
    invite = Invite(
        community_id=community.id,
        code=secrets.token_urlsafe(24),
        created_by=user.id,
        max_uses=data.max_uses,
        uses=0,
        expires_at=utcnow() + timedelta(hours=data.expires_in_hours),
    )
    db.add(invite)
    db.commit()
    db.refresh(invite)
    return _invite_out(invite)


def list_invites(db: Session, slug: str, user: User) -> list[InviteOut]:
    community = permissions.get_visible_community(db, slug, user)
    permissions.require_role(db, user, community, Role.ADMIN)
    stmt = (
        select(Invite)
        .where(Invite.community_id == community.id)
        .order_by(Invite.created_at.desc())
    )
    invites = db.scalars(stmt).all()
    return [_invite_out(inv) for inv in invites]


def revoke_invite(db: Session, slug: str, user: User, invite_id: int) -> None:
    community = permissions.get_visible_community(db, slug, user)
    permissions.require_role(db, user, community, Role.ADMIN)
    invite = db.scalar(
        select(Invite).where(Invite.id == invite_id, Invite.community_id == community.id)
    )
    if invite is None:
        raise NotFoundError("Invite not found")
    if invite.revoked_at is None:
        invite.revoked_at = utcnow()
        db.add(invite)
        db.commit()


def _invite_out(invite: Invite) -> InviteOut:
    return InviteOut(
        id=invite.id,
        code=invite.code,
        created_at=invite.created_at,
        expires_at=invite.expires_at,
        max_uses=invite.max_uses,
        uses=invite.uses,
        revoked=invite.revoked_at is not None,
    )


def _invite_invalid(invite: Invite | None) -> bool:
    if invite is None:
        return True
    now = utcnow()
    if invite.revoked_at is not None:
        return True
    if invite.expires_at <= now:
        return True
    if invite.max_uses is not None and invite.uses >= invite.max_uses:
        return True
    return False


def accept_invite(db: Session, user: User, code: str) -> CommunityOut:
    # NOTE on races: a read-then-write (check uses < max_uses, then increment in Python)
    # would let concurrent requests both pass the check and exceed max_uses. We instead
    # consume the invite with a single atomic conditional UPDATE and verify rowcount.
    # The increment and membership insert happen in one transaction so a membership
    # conflict rolls back the use increment too.
    invite = db.scalar(
        select(Invite).options(joinedload(Invite.community)).where(Invite.code == code.strip())
    )
    if _invite_invalid(invite):
        raise NotFoundError("Invite not found or no longer valid")

    existing = permissions.get_membership(db, user.id, invite.community_id)
    if existing is not None:
        # Already a member: do not consume a use.
        community = invite.community
        return _community_out(community, _member_count(db, community.id), existing.role)

    conditions = [
        Invite.id == invite.id,
        Invite.revoked_at.is_(None),
        Invite.expires_at > utcnow(),
    ]
    if invite.max_uses is not None:
        conditions.append(Invite.uses < Invite.max_uses)

    result = db.execute(
        update(Invite).where(and_(*conditions)).values(uses=Invite.uses + 1)
    )
    if result.rowcount != 1:
        db.rollback()
        raise NotFoundError("Invite not found or no longer valid")

    membership = Membership(
        user_id=user.id, community_id=invite.community_id, role=Role.MEMBER.value
    )
    db.add(membership)
    try:
        db.commit()
    except IntegrityError:
        # Concurrent join: rollback undoes the use increment; return existing membership.
        db.rollback()
        existing = permissions.get_membership(db, user.id, invite.community_id)
        if existing is not None:
            community = db.get(Community, invite.community_id)
            return _community_out(community, _member_count(db, community.id), existing.role)
        raise

    community = db.get(Community, invite.community_id)
    return _community_out(community, _member_count(db, community.id), Role.MEMBER.value)
