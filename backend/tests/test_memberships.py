from sqlalchemy import select

from app.models.invite import Invite
from app.models.membership import Membership
from tests.helpers_communities import (
    assert_no_sensitive,
    auth,
    create_community,
    login,
    make_community_with_members,
    register,
)


def test_join_public_is_idempotent_and_private_join_404(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub", visibility="public")
    # outsider joins
    r = c.post("/communities/pub/join", headers=auth(ctx["outsider"]))
    assert r.status_code == 200
    assert r.json()["my_role"] == "member"
    count1 = r.json()["member_count"]
    # idempotent
    r2 = c.post("/communities/pub/join", headers=auth(ctx["outsider"]))
    assert r2.status_code == 200
    assert r2.json()["member_count"] == count1

    # private join -> 404
    register(client, "alice")
    alice = login(client, "alice")
    register(client, "bob")
    bob = login(client, "bob")
    create_community(client, alice, slug="priv", name="Priv", visibility="private")
    r = c.post("/communities/priv/join", headers=auth(bob))
    assert r.status_code == 404
    assert r.json() == {"detail": "Community not found"}


def test_leave_member_ok_owner_blocked(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub2", visibility="public")
    r = c.post("/communities/pub2/leave", headers=auth(ctx["member"]))
    assert r.status_code == 204
    # owner cannot leave
    r = c.post("/communities/pub2/leave", headers=auth(ctx["owner"]))
    assert r.status_code == 409
    assert "Transfer ownership" in r.json()["detail"]


def test_role_change_promote_demote_and_restrictions(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub3", visibility="public")
    # owner promotes member
    r = c.patch(
        "/communities/pub3/members/member/role",
        json={"role": "admin"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 200
    assert r.json()["role"] == "admin"
    # demote
    r = c.patch(
        "/communities/pub3/members/member/role",
        json={"role": "member"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"
    # admin cannot change roles
    r = c.patch(
        "/communities/pub3/members/member/role",
        json={"role": "admin"},
        headers=auth(ctx["admin"]),
    )
    assert r.status_code == 403
    # cannot change owner
    r = c.patch(
        "/communities/pub3/members/owner/role",
        json={"role": "admin"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 409
    # cannot set owner via endpoint
    r = c.patch(
        "/communities/pub3/members/member/role",
        json={"role": "owner"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 422
    assert_no_sensitive(r.json())


def test_kick_rules(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub4", visibility="public")
    # admin can remove member but not admin/owner
    r = c.delete("/communities/pub4/members/member", headers=auth(ctx["admin"]))
    assert r.status_code == 204
    # re-add member
    assert c.post("/communities/pub4/join", headers=auth(ctx["member"])).status_code == 200
    # admin cannot remove admin (self-kick is rejected)
    r = c.delete("/communities/pub4/members/admin", headers=auth(ctx["admin"]))
    assert r.status_code == 409
    # admin cannot remove owner
    r = c.delete("/communities/pub4/members/owner", headers=auth(ctx["admin"]))
    assert r.status_code == 403
    # owner can remove admin
    r = c.delete("/communities/pub4/members/admin", headers=auth(ctx["owner"]))
    assert r.status_code == 204
    # cannot kick yourself
    r = c.delete("/communities/pub4/members/owner", headers=auth(ctx["owner"]))
    assert r.status_code == 409


def test_transfer_ownership(client):
    c, SessionLocal = client
    ctx = make_community_with_members(client, slug="pub5", visibility="public")
    # non-owner cannot transfer
    r = c.post(
        "/communities/pub5/transfer-ownership",
        json={"username": "member"},
        headers=auth(ctx["admin"]),
    )
    assert r.status_code == 403
    # non-member target fails
    r = c.post(
        "/communities/pub5/transfer-ownership",
        json={"username": "outsider"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 404
    # transfer to member
    r = c.post(
        "/communities/pub5/transfer-ownership",
        json={"username": "member"},
        headers=auth(ctx["owner"]),
    )
    assert r.status_code == 204
    # old owner is now admin, new owner is owner
    members = c.get("/communities/pub5/members", headers=auth(ctx["member"])).json()["items"]
    roles = {m["username"]: m["role"] for m in members}
    assert roles["member"] == "owner"
    assert roles["owner"] == "admin"
    # exactly one owner
    with SessionLocal() as db:
        from app.models.community import Community
        from app.models.user import User

        comm = db.scalar(select(Community).where(Community.slug == "pub5"))
        owners = db.scalars(
            select(Membership).where(
                Membership.community_id == comm.id, Membership.role == "owner"
            )
        ).all()
        assert len(owners) == 1
        member = db.scalar(select(User).where(User.username == "member"))
        assert owners[0].user_id == member.id


def test_delete_cascades_memberships_and_invites(client):
    c, SessionLocal = client
    ctx = make_community_with_members(client, slug="pub6", visibility="public")
    inv = c.post("/communities/pub6/invites", json={}, headers=auth(ctx["owner"]))
    assert inv.status_code == 201
    r = c.delete("/communities/pub6", headers=auth(ctx["owner"]))
    assert r.status_code == 204
    with SessionLocal() as db:
        assert db.scalar(select(Membership)) is None
        assert db.scalar(select(Invite)) is None
