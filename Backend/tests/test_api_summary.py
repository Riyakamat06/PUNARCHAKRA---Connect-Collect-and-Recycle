"""The profile summary numbers (seller, dealer, admin)."""
from .api_helpers import ask, make_admin, make_dealer, make_listing, post, register


def test_summary_for_seller_dealer_and_admin(client):
    seller = register(client, "SELLER", "s@test.in")
    dealer, dealer_id = make_dealer(client, "d@test.in", dist_km=2, rate=40)
    admin = make_admin(client)
    listing_id, _ = make_listing(client, seller, weight=100)
    rid = ask(client, seller, listing_id, [dealer_id])[0]

    first = client.get("/me/summary", headers=seller).json()["summary"]
    assert first["listings_total"] == 1 and first["requests_by_status"]["REQUESTED"] == 1
    assert first["total_received"] == 0.0

    post(client, dealer, f"/requests/{rid}/accept")
    post(client, dealer, f"/requests/{rid}/pickup", actual_kg=100)
    post(client, seller, f"/requests/{rid}/weight-response", response="AGREE")
    post(client, dealer, f"/requests/{rid}/payment", method="CASH")

    s = client.get("/me/summary", headers=seller).json()["summary"]
    assert s["requests_by_status"]["PAID"] == 1 and s["total_received"] == 4000.0 and s["listings_completed"] == 1
    d = client.get("/me/summary", headers=dealer).json()["summary"]
    assert d["finished_pickups"] == 1 and d["total_paid"] == 4000.0 and d["requests_total"] == 1
    a = client.get("/me/summary", headers=admin).json()["summary"]
    assert a["users_total"] == 3 and a["dealers_total"] == 1 and a["pending_reviews"] == 0


def test_dealer_without_profile_gets_a_hint(client):
    dealer = register(client, "DEALER", "new@test.in")
    assert client.get("/me/summary", headers=dealer).json()["summary"] == {"role": "DEALER", "profile_created": False}
