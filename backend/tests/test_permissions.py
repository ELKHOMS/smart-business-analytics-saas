def test_roles(client, admin, analyst, viewer):
    assert client.get("/api/users", headers=viewer).status_code == 403
    assert client.get("/api/users", headers=analyst).status_code == 403
    users = client.get("/api/users", headers=admin).json()
    assert {u["role"] for u in users} == {"admin", "analyst", "viewer"}
    # viewers can read dashboards but not import data
    assert client.get("/api/analytics/kpis", headers=viewer).status_code == 200
    r = client.post("/api/data/upload", headers=viewer, files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert r.status_code == 403


def test_admin_manages_team(client, admin):
    r = client.post("/api/users", headers=admin, json={"email": "new.analyst@nilehome.example",
                                                       "full_name": "New Analyst", "password": "pass-1234-x",
                                                       "role": "analyst"})
    assert r.status_code == 201
    uid = r.json()["id"]
    r = client.patch(f"/api/users/{uid}", headers=admin, json={"role": "viewer", "is_active": False})
    assert r.json()["role"] == "viewer" and r.json()["is_active"] is False
    # a deactivated user cannot log in
    r = client.post("/api/auth/login", data={"username": "new.analyst@nilehome.example", "password": "pass-1234-x"})
    assert r.status_code == 401
    assert client.post("/api/users", headers=admin, json={"email": "x@nilehome.example", "full_name": "X Y",
                                                          "password": "pass-1234-x", "role": "owner"}).status_code == 422


def test_admin_cannot_lock_themselves_out(client, admin):
    me = client.get("/api/auth/me", headers=admin).json()
    assert client.patch(f"/api/users/{me['id']}", headers=admin, json={"role": "viewer"}).status_code == 400
    assert client.patch(f"/api/users/{me['id']}", headers=admin, json={"is_active": False}).status_code == 400


def test_tenant_isolation(client, admin):
    r = client.post("/api/auth/register", json={"organization": "Fresh Bakery", "full_name": "Omar Nabil",
                                                 "email": "omar@bakery.example", "password": "bakery-pass-1"})
    fresh = {"Authorization": f"Bearer {r.json()['access_token']}"}
    # a brand-new company sees none of the demo company's data or users
    assert client.get("/api/analytics/kpis", headers=fresh).json() == {"empty": True}
    assert client.get("/api/analytics/filters", headers=fresh).json()["regions"] == []
    assert client.get("/api/analytics/products", headers=fresh).json() == []
    assert client.get("/api/data/export", headers=fresh).status_code == 404
    users = client.get("/api/users", headers=fresh).json()
    assert [u["email"] for u in users] == ["omar@bakery.example"]
    demo_user_id = client.get("/api/users", headers=admin).json()[0]["id"]
    assert client.patch(f"/api/users/{demo_user_id}", headers=fresh, json={"role": "viewer"}).status_code == 404


def test_audit_log(client, admin):
    rows = client.get("/api/audit", headers=admin).json()
    actions = {r["action"] for r in rows}
    assert {"login", "user_created", "user_updated"} <= actions
