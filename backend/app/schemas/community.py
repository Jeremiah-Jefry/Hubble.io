import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.roles import RESERVED_SLUGS

SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class CommunityCreate(BaseModel):
    name: str = Field(min_length=3, max_length=50)
    slug: str = Field(min_length=3, max_length=40)
    description: str | None = Field(default=None, max_length=500)
    visibility: str = "public"

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 3 or len(stripped) > 50:
            raise ValueError("name must be between 3 and 50 characters")
        return stripped

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str) -> str:
        slug = value.strip().lower()
        if len(slug) < 3 or len(slug) > 40 or not SLUG_RE.fullmatch(slug):
            raise ValueError("slug must be 3-40 chars: lowercase letters, numbers, single hyphens")
        if slug in RESERVED_SLUGS:
            raise ValueError("slug is reserved")
        return slug

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("visibility")
    @classmethod
    def validate_visibility(cls, value: str) -> str:
        if value not in {"public", "private"}:
            raise ValueError("visibility must be public or private")
        return value


class CommunityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=3, max_length=50)
    description: str | None = Field(default=None, max_length=500)
    visibility: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if len(stripped) < 3 or len(stripped) > 50:
            raise ValueError("name must be between 3 and 50 characters")
        return stripped

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        return _clean_optional(value)

    @field_validator("visibility")
    @classmethod
    def validate_visibility(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in {"public", "private"}:
            raise ValueError("visibility must be public or private")
        return value


class CommunityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None
    visibility: str
    created_at: datetime
    member_count: int
    my_role: str | None = None


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    display_name: str
    avatar_url: str | None
    role: str
    joined_at: datetime


class Page(BaseModel):
    items: list
    total: int
    limit: int
    offset: int


class CommunityPage(Page):
    items: list[CommunityOut]


class MemberPage(Page):
    items: list[MemberOut]


class RoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: str) -> str:
        if value not in {"admin", "member"}:
            raise ValueError("role must be admin or member")
        return value


class OwnershipTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        stripped = value.strip().lower()
        if not stripped:
            raise ValueError("username is required")
        return stripped


class InviteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expires_in_hours: int = Field(default=168, ge=1, le=720)
    max_uses: int | None = Field(default=None, ge=1, le=1000)


class InviteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    created_at: datetime
    expires_at: datetime
    max_uses: int | None
    uses: int
    revoked: bool


class InviteAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str

    @field_validator("code")
    @classmethod
    def clean_code(cls, value: str) -> str:
        code = value.strip()
        if not code:
            raise ValueError("code is required")
        return code
