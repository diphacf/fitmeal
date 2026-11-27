PROFILE = dict(height_cm=175, weight_kg=70, age=25, sex="male", activity_level="moderate", goal="keep_fit")
NEW_USER = dict(email="moi@example.com", password="Password123", full_name="Khách Mới", privacy_consent=True, **PROFILE)


def test_register_then_me(client):
    response = client.post("/api/auth/register", json=NEW_USER)
    assert response.status_code == 201
    assert client.get("/api/auth/me").json()["email"] == "moi@example.com"  # cookie HttpOnly đã được đặt


def test_register_requires_consent(client):
    assert client.post("/api/auth/register", json={**NEW_USER, "privacy_consent": False}).status_code == 400


def test_register_duplicate_email(client):
    client.post("/api/auth/register", json=NEW_USER)
    assert client.post("/api/auth/register", json=NEW_USER).status_code == 409


def test_login_wrong_password(client):
    assert client.post("/api/auth/login", json={"email": "an@t.vn", "password": "sai"}).status_code == 401


def test_logout_clears_session(client):
    client.post("/api/auth/register", json=NEW_USER)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401


def test_delete_account_anonymizes(client, customer, db):
    assert client.delete("/api/auth/me", headers=customer).json() == {"ok": True}
    assert client.post("/api/auth/login", json={"email": "an@t.vn", "password": "Password123"}).status_code == 401
