"""Issue #22: đổi món trong gói, chỉ món cùng diet_type, trong thời hạn gói."""
from datetime import date, timedelta

from backend.models import Meal, SubscriptionMenuChange
from tests.conftest import make_meal

TODAY = date.today()


def subscribe(client, headers):
    body = dict(plan_type="gym", duration_days=7, start_date=str(TODAY), payment_method="momo",
                delivery_address="12 Lê Lợi, Quận 1")
    return client.post("/api/subscriptions", headers=headers, json=body).json()["subscription_id"]


def change(client, headers, sub_id, meal_id=1, day=TODAY, slot="trua"):
    return client.patch(f"/api/subscriptions/{sub_id}/menu", headers=headers,
                        json={"date": str(day), "meal_slot": slot, "new_meal_id": meal_id})


def test_change_meal_same_diet(client, customer, db):
    sub_id = subscribe(client, customer)
    response = change(client, customer, sub_id, meal_id=1)  # Ức gà là món gym
    assert response.status_code == 200 and response.json()["meal_name"] == "Ức gà"
    assert any(r["meal_slot"] == "trua" and r["meal_id"] == 1 and r["portion_scale"] > 0
               for r in client.get(f"/api/subscriptions/{sub_id}/menu", headers=customer).json())


def test_changing_same_slot_twice_updates_instead_of_duplicating(client, customer, db):
    db.add(make_meal("Bò áp chảo", "gym"))
    db.commit()
    sub_id = subscribe(client, customer)
    change(client, customer, sub_id, meal_id=1)
    change(client, customer, sub_id, meal_id=5)
    row = db.query(SubscriptionMenuChange).filter_by(subscription_id=sub_id, date=TODAY, meal_slot="trua")
    assert row.count() == 1 and row.one().meal_id == 5


def test_other_diet_is_rejected(client, customer):
    sub_id = subscribe(client, customer)
    assert change(client, customer, sub_id, meal_id=2).status_code == 400  # Đậu hũ là món chay


def test_package_is_not_a_meal_choice(client, customer):
    sub_id = subscribe(client, customer)
    assert change(client, customer, sub_id, meal_id=4).status_code == 404  # meal 4 là gói, không phải món lẻ


def test_date_outside_package_is_rejected(client, customer):
    sub_id = subscribe(client, customer)
    assert change(client, customer, sub_id, day=TODAY + timedelta(days=7)).status_code == 400
    assert change(client, customer, sub_id, day=TODAY - timedelta(days=1)).status_code == 400


def test_out_of_stock_meal_is_rejected(client, customer, db):
    db.get(Meal, 1).stock = 0
    db.commit()
    sub_id = subscribe(client, customer)
    assert change(client, customer, sub_id).status_code == 409


def test_cannot_change_someone_elses_package(client, customer, other_customer):
    sub_id = subscribe(client, customer)
    assert change(client, other_customer, sub_id).status_code == 404
    assert client.get(f"/api/subscriptions/{sub_id}/menu", headers=other_customer).status_code == 404


def test_bad_slot_is_rejected(client, customer):
    sub_id = subscribe(client, customer)
    assert change(client, customer, sub_id, slot="dem").status_code == 400
