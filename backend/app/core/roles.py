from enum import StrEnum


class Role(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"

    @property
    def rank(self) -> int:
        return {"owner": 3, "admin": 2, "member": 1}[self.value]


def at_least(role: Role | str, minimum: Role | str) -> bool:
    role_value = Role(role)
    minimum_value = Role(minimum)
    return role_value.rank >= minimum_value.rank


RESERVED_SLUGS = {
    "mine",
    "new",
    "create",
    "join",
    "invites",
    "admin",
    "api",
    "search",
    "settings",
    "me",
}
