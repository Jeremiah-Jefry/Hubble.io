from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import UTCDateTime, utcnow


class Community(Base):
    __tablename__ = "communities"
    __table_args__ = (
        CheckConstraint(
            "visibility in ('public', 'private')",
            name="ck_communities_visibility",
        ),
        UniqueConstraint("slug", name="uq_communities_slug"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    slug: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    visibility: Mapped[str] = mapped_column(String(10), default="public")
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    memberships = relationship(
        "Membership",
        back_populates="community",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    invites = relationship(
        "Invite",
        back_populates="community",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
