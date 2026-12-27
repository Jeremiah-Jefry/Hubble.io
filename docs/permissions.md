# Permissions matrix (Module 4)

All endpoints require a valid bearer access token. Roles are hierarchical:
`owner` (rank 3) > `admin` (rank 2) > `member` (rank 1). `non_member` means
authenticated but with no membership in the community.

For a **public** community the matrix below is exact. For a **private**
community, a `non_member` receives `404 {"detail": "Community not found"}` on
every community-scoped endpoint (identical to a nonexistent slug, so existence
is not leaked); `POST /invites/accept` is community-agnostic and still works.

| Action | Endpoint | non_member | member | admin | owner |
| --- | --- | --- | --- | --- | --- |
| Browse public | `GET /communities` | 200 | 200 | 200 | 200 |
| List mine | `GET /communities/mine` | 200 | 200 | 200 | 200 |
| View detail | `GET /communities/{slug}` | 200 | 200 | 200 | 200 |
| Update name/description | `PATCH /communities/{slug}` | 403 | 403 | 200 | 200 |
| Change visibility | `PATCH /communities/{slug}` (`visibility`) | 403 | 403 | 403 | 200 |
| Delete community | `DELETE /communities/{slug}` | 403 | 403 | 403 | 204 |
| Join public | `POST /communities/{slug}/join` | 200 | 200 | 200 | 200 |
| Leave | `POST /communities/{slug}/leave` | 404 | 204 | 204 | 409 |
| List members | `GET /communities/{slug}/members` | 200 | 200 | 200 | 200 |
| Change a member's role | `PATCH /communities/{slug}/members/{username}/role` | 403 | 403 | 403 | 200 |
| Kick a member | `DELETE /communities/{slug}/members/{username}` | 403 | 403 | 204 | 204 |
| Transfer ownership | `POST /communities/{slug}/transfer-ownership` | 403 | 403 | 403 | 204 |
| Create invite | `POST /communities/{slug}/invites` | 403 | 403 | 201 | 201 |
| List invites | `GET /communities/{slug}/invites` | 403 | 403 | 200 | 200 |
| Revoke invite | `DELETE /communities/{slug}/invites/{invite_id}` | 403 | 403 | 204 | 204 |
| Accept invite | `POST /invites/accept` | 200 | 200 | 200 | 200 |

Additional invariants enforced in `app/services/community_service.py`:
- `change_role` only accepts `admin`/`member`, target must be a current member
  who is not the owner (cannot change the owner's role).
- `remove_member`: admins may remove only `member` rows; owners may remove
  `admin` and `member`; nobody can remove the owner; self-kick returns 409
  (use leave).
- `leave`: owner cannot leave (409 "Transfer ownership or delete the
  community first").
- `transfer_ownership`: target must be an existing member; in one transaction
  the target becomes owner and the old owner becomes admin (exactly one owner).
- `accept_invite`: already-a-member returns the membership without consuming a
  use; invalid/expired/revoked/exhausted/unknown codes all return the identical
  404 "Invite not found or no longer valid".
