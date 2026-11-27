from tests.conftest import give_paid_order


def names(response):
    assert response.status_code == 200, response.text
    return [m["name"] for m in response.json()]


def test_filter_diet_and_meal_type(client):
    assert names(client.get("/api/meals?diet_type=chay")) == ["Đậu hũ"]
    assert names(client.get("/api/meals?meal_type=subscription")) == ["Gói Gym 7 ngày"]


def test_search(client):
    assert names(client.get("/api/meals", params={"q": "cá hồi"})) == ["Cá hồi"]


def test_sort_price(client):
    assert names(client.get("/api/meals?meal_type=retail&sort_by=price_asc"))[0] == "Đậu hũ"
    assert names(client.get("/api/meals?meal_type=retail&sort_by=price_desc"))[0] == "Cá hồi"


def test_calorie_range(client):
    assert names(client.get("/api/meals?max_cal=450")) == ["Đậu hũ"]


def test_invalid_sort_is_rejected(client):
    assert client.get("/api/meals?sort_by=drop_table").status_code == 400


def test_meal_detail_and_404(client):
    assert client.get("/api/meals/1").json()["old_price"] == 85000
    assert client.get("/api/meals/999").status_code == 404


def test_review_flow(client, customer, db):
    give_paid_order(db, 2, 1)  # an (id=2) đã mua Ức gà (id=1) nên được đánh giá
    created = client.post("/api/meals/1/reviews", headers=customer, json={"rating": 4, "comment": "Ngon"})
    assert created.status_code == 201
    data = client.get("/api/meals/1/reviews").json()
    assert data["avg_rating"] == 4.0
    assert data["reviews"][0]["author"] == "An"  # không lộ họ tên đầy đủ


def test_review_requires_login_and_valid_rating(client, customer):
    client.cookies.clear()
    assert client.post("/api/meals/1/reviews", json={"rating": 5, "comment": "x"}).status_code == 401
    assert client.post("/api/meals/1/reviews", headers=customer, json={"rating": 9, "comment": "x"}).status_code == 400


def test_feedback(client):
    body = dict(full_name="A", email="a@example.com", subject="Hỏi", message="Tư vấn giúp")
    assert client.post("/api/feedbacks", json=body).json()["ok"] is True
    assert client.post("/api/feedbacks", json={**body, "message": "x" * 2001}).status_code == 400


def test_pages_render(client):
    for path in ("/", "/subscription", "/cart", "/login", "/policy", "/contact", "/meals/1"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert 'name="viewport"' in response.text


def test_health(client):
    assert client.get("/health").json() == {"ok": True}
