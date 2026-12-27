from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models.invite import Invite
from tests.helpers_communities import (
    assert_no_sensitive,
    auth,
    create_community,
    login,
    make_community_with_members,
    parse_utc,
    register,
)


def test_invite_create_list_revoke(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub", visibility="public")
    r = c.post(
        "/communities/pub/invites",
        json={"expires_in_hours": 24, "max_uses": 5},
        headers=auth(ctx["admin"]),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["max_uses"] == 5
    assert body["uses"] == 0
    assert body["revoked"] is False
    assert len(body["code"]) >= 20
    parse_utc(body["created_at"])
    parse_utc(body["expires_at"])
    assert_no_sensitive(body)

    lst = c.get("/communities/pub/invites", headers=auth(ctx["owner"]))
    assert lst.status_code == 200
    assert len(lst.json()) == 1

    rv = c.delete(f"/communities/pub/invites/{body['id']}", headers=auth(ctx["admin"]))
    assert rv.status_code == 204
    # idempotent revoke
    rv2 = c.delete(f"/communities/pub/invites/{body['id']}", headers=auth(ctx["admin"]))
    assert rv2.status_code == 204
    lst2 = c.get("/communities/pub/invites", headers=auth(ctx["owner"]))
    assert lst2.json()[0]["revoked"] is True


def test_accept_invite_happy_path_and_private_join_only_via_invite(client):
    c, _ = client
    register(client, "alice")
    register(client, "bob")
    alice = login(client, "alice")
    bob = login(client, "bob")
    create_community(client, alice, slug="secret", name="Secret", visibility="private")

    # bob cannot see or join
    assert c.get("/communities/secret", headers=auth(bob)).status_code == 404
    assert c.post("/communities/secret/join", headers=auth(bob)).status_code == 404

    inv = c.post("/communities/secret/invites", json={}, headers=auth(alice))
    assert inv.status_code == 201
    code = inv.json()["code"]

    r = c.post("/invites/accept", json={"code": code}, headers=auth(bob))
    assert r.status_code == 200
    assert r.json()["slug"] == "secret"
    assert r.json()["my_role"] == "member"
    # now bob can see
    r2 = c.get("/communities/secret", headers=auth(bob))
    assert r2.status_code == 200


def test_invite_expired_revoked_max_uses_and_unknown(client):
    c, SessionLocal = client
    ctx = make_community_with_members(client, slug="pub2", visibility="public")
    register(client, "user1")
    register(client, "user2")
    user1 = login(client, "user1")
    user2 = login(client, "user2")

    # expired: create then force expires_at in past
    inv = c.post("/communities/pub2/invites", json={}, headers=auth(ctx["owner"]))
    code = inv.json()["code"]
    inv_id = inv.json()["id"]
    with SessionLocal() as db:
        row = db.scalar(select(Invite).where(Invite.id == inv_id))
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    r = c.post("/invites/accept", json={"code": code}, headers=auth(user1))
    assert r.status_code == 404
    assert r.json() == {"detail": "Invite not found or no longer valid"}

    # revoked
    inv2 = c.post("/communities/pub2/invites", json={}, headers=auth(ctx["owner"]))
    code2 = inv2.json()["code"]
    c.delete(f"/communities/pub2/invites/{inv2.json()['id']}", headers=auth(ctx["owner"]))
    r = c.post("/invites/accept", json={"code": code2}, headers=auth(user1))
    assert r.status_code == 404
    assert r.json() == {"detail": "Invite not found or no longer valid"}

    # max_uses = 1
    inv3 = c.post(
        "/communities/pub2/invites", json={"max_uses": 1}, headers=auth(ctx["owner"])
    )
    code3 = inv3.json()["code"]
    r1 = c.post("/invites/accept", json={"code": code3}, headers=auth(user1))
    assert r1.status_code == 200
    r2 = c.post("/invites/accept", json={"code": code3}, headers=auth(user2))
    assert r2.status_code == 404
    assert r2.json() == {"detail": "Invite not found or no longer valid"}

    # unknown code gives identical 404
    r3 = c.post("/invites/accept", json={"code": "totally-unknown-code"}, headers=auth(user2))
    assert r3.status_code == 404
    assert r3.json() == {"detail": "Invite not found or no longer valid"}


def test_accept_invite_already_member_does_not_consume_use(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub3", visibility="public")
    inv = c.post(
        "/communities/pub3/invites", json={"max_uses": 1}, headers=auth(ctx["owner"])
    )
    code = inv.json()["code"]
    # member is already a member
    r = c.post("/invites/accept", json={"code": code}, headers=auth(ctx["member"]))
    assert r.status_code == 200
    assert r.json()["my_role"] == "member"
    # uses not consumed
    lst = c.get("/communities/pub3/invites", headers=auth(ctx["owner"]))
    inv_row = [i for i in lst.json() if i["code"] == code][0]
    assert inv_row["uses"] == 0
    # outsider can still use it
    r2 = c.post("/invites/accept", json={"code": code}, headers=auth(ctx["outsider"]))
    assert r2.status_code == 200
