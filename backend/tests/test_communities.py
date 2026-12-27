
from sqlalchemy import event, select

from app.models.membership import Membership
from tests.helpers_communities import (
    assert_no_sensitive,
    auth,
    create_community,
    login,
    make_community_with_members,
    parse_utc,
    register,
)


def test_create_community_creates_owner_membership(client):
    c, SessionLocal = client
    register(client, "alice")
    token = login(client, "alice")
    r = create_community(client, token, name="Dev Hub", slug="dev-hub", description="desc")
    assert r.status_code == 201
    body = r.json()
    assert body["slug"] == "dev-hub"
    assert body["name"] == "Dev Hub"
    assert body["member_count"] == 1
    assert body["my_role"] == "owner"
    parse_utc(body["created_at"])
    assert_no_sensitive(body)
    with SessionLocal() as db:
        m = db.scalar(select(Membership))
        assert m.role == "owner"


def test_create_duplicate_slug_409(client):
    c, _ = client
    register(client, "alice")
    register(client, "bob")
    t1 = login(client, "alice")
    t2 = login(client, "bob")
    assert create_community(client, t1, slug="same-slug").status_code == 201
    r = create_community(client, t2, slug="same-slug", name="Other")
    assert r.status_code == 409
    assert r.json()["detail"] == "Slug already taken"


def test_create_reserved_and_bad_slug_422(client):
    c, _ = client
    register(client, "alice")
    token = login(client, "alice")
    reserved = [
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
    ]
    for slug in reserved:
        r = create_community(client, token, slug=slug, name="Name")
        assert r.status_code == 422
    for slug in ["has space", "-lead", "trail-", "a--b", "ab", "a" * 41, "ok_"]:
        r = create_community(client, token, slug=slug, name="Name")
        assert r.status_code == 422
    # upper-case input is normalized to lowercase and accepted
    r = create_community(client, token, slug="MiXeD-Case", name="Mixed")
    assert r.status_code == 201
    assert r.json()["slug"] == "mixed-case"


def test_create_invalid_visibility_422(client):
    c, _ = client
    register(client, "alice")
    token = login(client, "alice")
    r = c.post(
        "/communities",
        json={"name": "Name", "slug": "ok-slug", "visibility": "secret"},
        headers=auth(token),
    )
    assert r.status_code == 422


def test_owner_can_own_at_most_10(client):
    c, _ = client
    register(client, "alice")
    token = login(client, "alice")
    for i in range(10):
        r = create_community(client, token, slug=f"c-{i}", name=f"Comm {i}")
        assert r.status_code == 201
    r = create_community(client, token, slug="c-10", name="Comm 10")
    assert r.status_code == 409


def test_browse_public_only_filter_pagination_member_count(client):
    c, _ = client
    register(client, "alice")
    register(client, "bob")
    alice = login(client, "alice")
    bob = login(client, "bob")
    assert (
        create_community(client, alice, slug="public-one", name="Alpha").status_code == 201
    )
    assert (
        create_community(client, alice, slug="public-two", name="Beta").status_code == 201
    )
    assert (
        create_community(
            client, alice, slug="private-one", name="Gamma", visibility="private"
        ).status_code
        == 201
    )
    # bob joins public-one
    assert c.post("/communities/public-one/join", headers=auth(bob)).status_code == 200

    r = c.get("/communities", headers=auth(bob))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2
    slugs = [item["slug"] for item in body["items"]]
    assert "private-one" not in slugs
    assert slugs == ["public-two", "public-one"]  # newest first
    counts = {item["slug"]: item["member_count"] for item in body["items"]}
    assert counts["public-one"] == 2
    assert counts["public-two"] == 1
    assert_no_sensitive(body)

    # case-insensitive filter
    r = c.get("/communities?query=alp", headers=auth(bob))
    assert r.status_code == 200
    assert [i["slug"] for i in r.json()["items"]] == ["public-one"]
    assert r.json()["total"] == 1

    # pagination
    r = c.get("/communities?limit=1&offset=1", headers=auth(bob))
    assert r.status_code == 200
    body = r.json()
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert body["total"] == 2
    assert [i["slug"] for i in body["items"]] == ["public-one"]


def test_list_query_count_does_not_scale_with_communities(client):
    c, SessionLocal = client
    register(client, "alice")
    token = login(client, "alice")
    for i in range(3):
        r = create_community(client, token, slug=f"comm-{i}", name=f"Comm {i}")
        assert r.status_code == 201

    def count_queries(n_more):
        for i in range(n_more):
            r = create_community(
                client, token, slug=f"extra-{n_more}-{i}", name=f"E{n_more}{i}"
            )
            assert r.status_code == 201
        engine = SessionLocal.kw["bind"]
        statements = []
        def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)
        event.listen(engine, "before_cursor_execute", before_cursor_execute)
        try:
            r = c.get("/communities?limit=50&offset=0", headers=auth(token))
            assert r.status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", before_cursor_execute)
        return len(statements)

    count_3 = count_queries(0)  # already have 3
    # add 7 more (total 10)
    count_10 = count_queries(7)
    # same number of SELECT statements (page query + count query)
    assert count_3 == count_10


def test_private_visibility_hidden_as_404(client):
    c, _ = client
    register(client, "alice")
    register(client, "bob")
    alice = login(client, "alice")
    bob = login(client, "bob")
    r = create_community(client, alice, slug="secret", name="Secret", visibility="private")
    assert r.status_code == 201

    r_private = c.get("/communities/secret", headers=auth(bob))
    r_missing = c.get("/communities/nope", headers=auth(bob))
    assert r_private.status_code == 404
    assert r_missing.status_code == 404
    assert r_private.json() == r_missing.json() == {"detail": "Community not found"}


def test_mine_lists_memberships(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub", visibility="public")
    r = c.get("/communities/mine", headers=auth(ctx["member"]))
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["slug"] == "pub"
    assert body[0]["my_role"] == "member"


def test_update_and_delete_permissions(client):
    c, _ = client
    ctx = make_community_with_members(client, slug="pub2", visibility="public")
    # admin can update name/desc
    r = c.patch(
        "/communities/pub2",
        json={"name": "Renamed", "description": "x"},
        headers=auth(ctx["admin"]),
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Renamed"
    # admin cannot change visibility
    r = c.patch("/communities/pub2", json={"visibility": "private"}, headers=auth(ctx["admin"]))
    assert r.status_code == 403
    # owner can change visibility
    r = c.patch("/communities/pub2", json={"visibility": "private"}, headers=auth(ctx["owner"]))
    assert r.status_code == 200
    assert r.json()["visibility"] == "private"
    # non-owner cannot delete
    r = c.delete("/communities/pub2", headers=auth(ctx["admin"]))
    assert r.status_code == 403
    # owner delete
    r = c.delete("/communities/pub2", headers=auth(ctx["owner"]))
    assert r.status_code == 204
    # gone
    r = c.get("/communities/pub2", headers=auth(ctx["owner"]))
    assert r.status_code == 404
