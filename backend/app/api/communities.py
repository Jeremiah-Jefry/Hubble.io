from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.community import (
    CommunityCreate,
    CommunityOut,
    CommunityPage,
    CommunityUpdate,
    InviteCreate,
    InviteOut,
    MemberOut,
    MemberPage,
    OwnershipTransfer,
    RoleUpdate,
)
from app.services import community_service

router = APIRouter(prefix="/communities", tags=["communities"])

Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("", response_model=CommunityOut, status_code=201)
def create_community(payload: CommunityCreate, current_user: CurrentUser, db: Db) -> CommunityOut:
    return community_service.create_community(db, current_user, payload)


@router.get("", response_model=CommunityPage)
def list_communities(
    current_user: CurrentUser,
    db: Db,
    query: str | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> CommunityPage:
    items, total = community_service.list_public(db, query, limit, offset)
    return CommunityPage(items=items, total=total, limit=limit, offset=offset)


@router.get("/mine", response_model=list[CommunityOut])
def list_my_communities(current_user: CurrentUser, db: Db) -> list[CommunityOut]:
    return community_service.list_mine(db, current_user)


@router.get("/{slug}", response_model=CommunityOut)
def get_community(slug: str, current_user: CurrentUser, db: Db) -> CommunityOut:
    return community_service.get_detail(db, slug, current_user)


@router.patch("/{slug}", response_model=CommunityOut)
def update_community(
    slug: str, payload: CommunityUpdate, current_user: CurrentUser, db: Db
) -> CommunityOut:
    return community_service.update_community(db, slug, current_user, payload)


@router.delete("/{slug}", status_code=204)
def delete_community(slug: str, current_user: CurrentUser, db: Db) -> None:
    community_service.delete_community(db, slug, current_user)


@router.post("/{slug}/join", response_model=CommunityOut)
def join_community(slug: str, current_user: CurrentUser, db: Db) -> CommunityOut:
    return community_service.join_public(db, slug, current_user)


@router.post("/{slug}/leave", status_code=204)
def leave_community(slug: str, current_user: CurrentUser, db: Db) -> None:
    community_service.leave_community(db, slug, current_user)


@router.get("/{slug}/members", response_model=MemberPage)
def list_members(
    slug: str,
    current_user: CurrentUser,
    db: Db,
    limit: int = Query(default=20, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
) -> MemberPage:
    items, total = community_service.list_members(db, slug, current_user, limit, offset)
    return MemberPage(items=items, total=total, limit=limit, offset=offset)


@router.patch("/{slug}/members/{username}/role", response_model=MemberOut)
def change_member_role(
    slug: str,
    username: str,
    payload: RoleUpdate,
    current_user: CurrentUser,
    db: Db,
) -> MemberOut:
    return community_service.change_role(db, slug, current_user, username, payload)


@router.delete("/{slug}/members/{username}", status_code=204)
def remove_member(slug: str, username: str, current_user: CurrentUser, db: Db) -> None:
    community_service.remove_member(db, slug, current_user, username)


@router.post("/{slug}/transfer-ownership", status_code=204)
def transfer_ownership(
    slug: str,
    payload: OwnershipTransfer,
    current_user: CurrentUser,
    db: Db,
) -> None:
    community_service.transfer_ownership(db, slug, current_user, payload.username)


@router.post("/{slug}/invites", response_model=InviteOut, status_code=201)
def create_invite(
    slug: str, payload: InviteCreate, current_user: CurrentUser, db: Db
) -> InviteOut:
    return community_service.create_invite(db, slug, current_user, payload)


@router.get("/{slug}/invites", response_model=list[InviteOut])
def list_invites(slug: str, current_user: CurrentUser, db: Db) -> list[InviteOut]:
    return community_service.list_invites(db, slug, current_user)


@router.delete("/{slug}/invites/{invite_id}", status_code=204)
def revoke_invite(
    slug: str, invite_id: int, current_user: CurrentUser, db: Db
) -> None:
    community_service.revoke_invite(db, slug, current_user, invite_id)
