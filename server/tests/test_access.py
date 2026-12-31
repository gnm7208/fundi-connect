"""What strangers and the wrong person must not be able to see or do."""

import pytest

from server.extensions import visitor_address
from server.models.booking import Booking
from server.models.escrow import EscrowTransaction
from server.models.user import User
from server.services.escrow_service import EscrowService
from server.tests.conftest import auth_header_for
from server.utils.errors import EscrowError


def make_booking(db, customer, fundi, status="in_progress", escrow_status="held_in_escrow"):
    booking = Booking(
        customer_id=customer.id,
        fundi_id=fundi.id,
        title="Kitchen tap",
        agreed_amount_cents=300000,
        location_name="Kilimani",
        status=status,
    )
    db.session.add(booking)
    db.session.flush()
    escrow = EscrowTransaction(
        booking_id=booking.id,
        customer_id=customer.id,
        fundi_id=fundi.id,
        amount_cents=300000,
        platform_fee_cents=30000,
        fundi_payout_cents=270000,
        status=escrow_status,
        checkout_request_id="ws_CO_test",
    )
    db.session.add(escrow)
    db.session.commit()
    return booking, escrow


def callback(amount=3000):
    items = [{"Name": "MpesaReceiptNumber", "Value": "QWE1234567"}]
    if amount is not None:
        items.append({"Name": "Amount", "Value": amount})
    return {
        "Body": {
            "stkCallback": {
                "CheckoutRequestID": "ws_CO_test",
                "ResultCode": 0,
                "CallbackMetadata": {"Item": items},
            }
        }
    }


def file_dispute(client, headers, booking):
    return client.post(
        "/api/v1/disputes",
        json={
            "booking_id": booking.id,
            "reason": "The work was not finished",
            "customer_statement": "The tap still leaks every night.",
        },
        headers=headers,
    )


def test_nobody_can_sign_up_as_an_administrator(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sneaky@example.com",
            "phone": "0712345678",
            "password": "password123",
            "full_name": "Sneaky Person",
            "role": "admin",
        },
    )
    assert res.status_code == 422
    assert User.query.filter_by(email="sneaky@example.com").first() is None


def test_public_jobs_hide_contacts_place_and_prices(
    app, client, sample_customer, sample_fundi, sample_category
):
    owner = auth_header_for(app, sample_customer)
    fundi = auth_header_for(app, sample_fundi)
    job = client.post(
        "/api/v1/service-requests",
        json={
            "category_id": sample_category.id,
            "title": "Bathroom shower repair",
            "description": "Shower head broken and pipe leaking.",
            "location_name": "Westlands",
            "latitude": -1.26,
            "longitude": 36.8,
        },
        headers=owner,
    ).get_json()["service_request"]
    client.post(
        f"/api/v1/service-requests/{job['id']}/quotes", json={"amount_cents": 280000}, headers=fundi
    )

    listed = client.get("/api/v1/service-requests").get_json()["service_requests"][0]
    opened = client.get(f"/api/v1/service-requests/{job['id']}").get_json()["service_request"]
    for seen in (listed, opened):
        assert not {"customer_phone", "latitude", "longitude"} & set(seen)
        assert seen["customer_name"] == "Jane"
        assert seen["quote_count"] == 1
    assert opened["quotes"] == []

    url = f"/api/v1/service-requests/{job['id']}"
    mine = client.get(url, headers=owner).get_json()["service_request"]
    assert mine["customer_phone"] and mine["latitude"] == -1.26 and len(mine["quotes"]) == 1
    theirs = client.get(url, headers=fundi).get_json()["service_request"]
    assert "customer_phone" not in theirs and len(theirs["quotes"]) == 1


def test_public_fundi_profile_has_no_phone(client, sample_fundi):
    assert "phone" not in client.get(f"/api/v1/fundis/{sample_fundi.id}").get_json()["fundi"]


def test_payment_message_needs_the_secret(
    app, client, db, monkeypatch, sample_customer, sample_fundi
):
    _, escrow = make_booking(db, sample_customer, sample_fundi, "accepted_unpaid", "pending")
    monkeypatch.setitem(app.config, "DARAJA_SIMULATION_MODE", False)
    path = "/api/v1/payments/daraja/callback"

    # Real payments with no secret set: nobody is believed.
    assert client.post(path, json=callback()).status_code == 403

    monkeypatch.setitem(app.config, "DARAJA_CALLBACK_TOKEN", "right-secret")
    assert client.post(path, json=callback()).status_code == 403
    assert client.post(f"{path}/wrong-secret", json=callback()).status_code == 403
    client.post(f"{path}/right-secret", json=callback(amount=None))
    db.session.refresh(escrow)
    assert escrow.status == "pending"

    assert client.post(f"{path}/right-secret", json=callback()).status_code == 200
    db.session.refresh(escrow)
    assert escrow.status == "held_in_escrow"


@pytest.mark.parametrize("status", ["released", "refunded"])
def test_repeated_payment_message_does_not_bring_money_back(
    db, sample_customer, sample_fundi, status
):
    _, escrow = make_booking(db, sample_customer, sample_fundi, "completed", status)
    with pytest.raises(EscrowError):
        EscrowService.process_successful_payment("ws_CO_test", "QWE1234567", 300000)
    assert escrow.status == status


def test_payment_status_is_only_for_the_two_sides(app, client, db, sample_customer, sample_fundi):
    make_booking(db, sample_customer, sample_fundi)
    stranger = User(email="s@example.com", phone="254733000333", role="customer", full_name="S S")
    stranger.set_password("password123")
    db.session.add(stranger)
    db.session.commit()
    url = "/api/v1/payments/status/ws_CO_test"
    assert client.get(url, headers=auth_header_for(app, stranger)).status_code == 404
    assert client.get(url, headers=auth_header_for(app, sample_customer)).status_code == 200


@pytest.mark.parametrize("escrow_status", ["pending", "released", "refunded"])
def test_dispute_needs_money_in_escrow(
    app, client, db, sample_customer, sample_fundi, escrow_status
):
    booking, escrow = make_booking(
        db, sample_customer, sample_fundi, "completed", escrow_status=escrow_status
    )
    res = file_dispute(client, auth_header_for(app, sample_customer), booking)
    assert res.status_code == 422
    db.session.refresh(escrow)
    assert escrow.status == escrow_status


def test_dispute_is_answered_by_the_other_side_and_settled_once(
    app, client, db, sample_customer, sample_fundi, sample_admin
):
    booking, _ = make_booking(db, sample_customer, sample_fundi)
    customer = auth_header_for(app, sample_customer)
    fundi = auth_header_for(app, sample_fundi)
    admin = auth_header_for(app, sample_admin)
    dispute_id = file_dispute(client, customer, booking).get_json()["dispute"]["id"]
    answer = {"fundi_statement": "I agree, I never went back."}
    respond = f"/api/v1/disputes/{dispute_id}/respond"
    resolve = f"/api/v1/admin/disputes/{dispute_id}/resolve"
    ruling = {"action": "payout_fundi", "resolution": "Work was finished."}

    assert client.post(respond, json=answer, headers=customer).status_code == 403
    cancel = client.patch(
        f"/api/v1/bookings/{booking.id}/status", json={"status": "cancelled"}, headers=customer
    )
    assert cancel.status_code == 403
    assert client.post(respond, json=answer, headers=fundi).status_code == 200

    before = sample_fundi.wallet.balance_cents
    assert client.post(resolve, json=ruling, headers=admin).status_code == 200
    assert client.post(resolve, json=ruling, headers=admin).status_code == 409
    assert client.post(respond, json=answer, headers=fundi).status_code == 409
    db.session.expire_all()
    assert sample_fundi.wallet.balance_cents == before + 270000


def test_demo_administrator_does_not_see_what_people_typed(
    app, client, db, monkeypatch, sample_fundi, sample_admin
):
    sample_fundi.fundi_profile.verification_status = "pending"
    sample_fundi.fundi_profile.id_number = "12345678"
    db.session.commit()
    url = "/api/v1/admin/fundis/pending-verification"
    headers = auth_header_for(app, sample_admin)
    assert client.get(url, headers=headers).get_json()["pending_fundis"][0]["id_number"]
    monkeypatch.setitem(app.config, "ALLOW_SIMULATED_PAYMENTS", True)
    body = client.get(url, headers=headers).get_data(as_text=True)
    assert "12345678" not in body and sample_fundi.phone not in body


def test_limits_count_each_visitor(app, monkeypatch):
    sent = {"CF-Connecting-IP": "41.90.1.2"}
    with app.test_request_context(headers=sent, environ_base={"REMOTE_ADDR": "10.0.0.1"}):
        monkeypatch.delenv("RENDER", raising=False)
        assert visitor_address() == "10.0.0.1"
        monkeypatch.setenv("RENDER", "true")
        assert visitor_address() == "41.90.1.2"
