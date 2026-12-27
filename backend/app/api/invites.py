from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.community import CommunityOut, InviteAccept
from app.services import community_service

router = APIRouter(prefix="/invites", tags=["invites"])

Db = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.post("/accept", response_model=CommunityOut)
def accept_invite(payload: InviteAccept, current_user: CurrentUser, db: Db) -> CommunityOut:
    return community_service.accept_invite(db, current_user, payload.code)
