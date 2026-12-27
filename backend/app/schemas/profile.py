from datetime import datetime
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.profile import Profile


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    display_name: str
    headline: str | None
    bio: str | None
    location: str | None
    website: str | None
    avatar_url: str | None
    member_since: datetime
    updated_at: datetime

    @classmethod
    def from_profile(cls, profile: Profile) -> "ProfileOut":
        return cls(
            username=profile.user.username,
            display_name=profile.display_name,
            headline=profile.headline,
            bio=profile.bio,
            location=profile.location,
            website=profile.website,
            avatar_url=profile.avatar_url,
            member_since=profile.user.created_at,
            updated_at=profile.updated_at,
        )


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=50)
    headline: str | None = Field(default=None, max_length=120)
    bio: str | None = Field(default=None, max_length=500)
    location: str | None = Field(default=None, max_length=100)
    website: str | None = None

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("display_name cannot be null")
        stripped = value.strip()
        if not stripped:
            raise ValueError("display_name cannot be empty")
        return stripped

    @staticmethod
    def _clean_optional(value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("headline", "bio", "location")
    @classmethod
    def clean_text(cls, value: str | None) -> str | None:
        return cls._clean_optional(value)

    @field_validator("website")
    @classmethod
    def validate_website(cls, value: str | None) -> str | None:
        cleaned = cls._clean_optional(value)
        if cleaned is None:
            return None
        if len(cleaned) > 200:
            raise ValueError("website must be at most 200 characters")
        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("website must be an http or https URL")
        return cleaned
