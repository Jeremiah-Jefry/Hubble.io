from datetime import datetime

REGISTER = "/auth/register"
LOGIN = "/auth/login"


def register(client, username, email=None, password="password123"):
    c, _ = client
    email = email or f"{username.lower()}@example.com"
    r = c.post(REGISTER, json={"username": username, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return r.json()


def login(client, username, password="password123"):
    c, _ = client
    r = c.post(LOGIN, data={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create_community(
    client,
    token,
    *,
    name="My Community",
    slug="my-community",
    description=None,
    visibility="public",
):
    c, _ = client
    payload = {"name": name, "slug": slug, "visibility": visibility}
    if description is not None:
        payload["description"] = description
    return c.post("/communities", json=payload, headers=auth(token))


def make_community_with_members(client, *, slug="test-comm", visibility="public"):
    # owner, admin, member, outsider
    register(client, "owner", "owner@example.com")
    register(client, "admin", "admin@example.com")
    register(client, "member", "member@example.com")
    register(client, "outsider", "outsider@example.com")
    owner_t = login(client, "owner")
    admin_t = login(client, "admin")
    member_t = login(client, "member")
    outsider_t = login(client, "outsider")
    r = create_community(client, owner_t, slug=slug, visibility=visibility)
    assert r.status_code == 201, r.text
    # add member by join (public) or invite; for private we use invite
    if visibility == "public":
        assert (
            client[0].post(f"/communities/{slug}/join", headers=auth(admin_t)).status_code == 200
        )
        assert (
            client[0].post(f"/communities/{slug}/join", headers=auth(member_t)).status_code == 200
        )
        # promote admin
        pr = client[0].patch(
            f"/communities/{slug}/members/admin/role",
            json={"role": "admin"},
            headers=auth(owner_t),
        )
        assert pr.status_code == 200
    else:
        # invite both
        for t in (admin_t, member_t):
            inv = client[0].post(f"/communities/{slug}/invites", json={}, headers=auth(owner_t))
            assert inv.status_code == 201
            ac = client[0].post(
                "/invites/accept", json={"code": inv.json()["code"]}, headers=auth(t)
            )
            assert ac.status_code == 200
        pr = client[0].patch(
            f"/communities/{slug}/members/admin/role",
            json={"role": "admin"},
            headers=auth(owner_t),
        )
        assert pr.status_code == 200
    return {
        "slug": slug,
        "owner": owner_t,
        "admin": admin_t,
        "member": member_t,
        "outsider": outsider_t,
    }


def parse_utc(value):
    dt = datetime.fromisoformat(value)
    assert dt.tzinfo is not None
    assert dt.utcoffset().total_seconds() == 0
    return dt


def assert_no_sensitive(data):
    text = str(data).lower()
    assert "email" not in text
    assert "password" not in text
