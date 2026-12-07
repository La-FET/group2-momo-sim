"""System tests: complete user journeys through the web pages."""

import pytest

pytestmark = pytest.mark.system


def register(client, name, phone, pin):
    return client.post("/register", data={
        "name": name, "phone": phone, "pin": pin, "pin_confirm": pin,
    }, follow_redirects=True)


def login(client, phone, pin):
    return client.post("/login", data={"phone": phone, "pin": pin}, follow_redirects=True)


@pytest.fixture
def two_users(client):
    register(client, "Alice Ngono", "677000001", "4821")
    register(client, "Bob Tabi", "699000002", "7350")
    login(client, "677000001", "4821")
    client.post("/deposit", data={"amount": "50000"})
    return client


def test_home_redirects_anonymous_user_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_protected_pages_require_login(client):
    for page in ["/dashboard", "/deposit", "/transfer", "/history"]:
        response = client.get(page, follow_redirects=True)
        assert b"Please log in first" in response.data


def test_register_then_login_shows_dashboard(client):
    response = register(client, "Alice Ngono", "677000001", "4821")
    assert b"Account created" in response.data
    response = login(client, "677000001", "4821")
    assert b"Hello, Alice Ngono" in response.data
    assert b"0 FCFA" in response.data


def test_invalid_registration_keeps_typed_data(client):
    response = client.post("/register", data={
        "name": "Alice Ngono", "phone": "12345", "pin": "4821", "pin_confirm": "4821",
    })
    assert response.status_code == 400
    assert b"valid Cameroon mobile number" in response.data
    assert b'value="Alice Ngono"' in response.data


def test_wrong_pin_login_shows_attempts_left(client):
    register(client, "Alice Ngono", "677000001", "4821")
    response = client.post("/login", data={"phone": "677000001", "pin": "0001"})
    assert response.status_code == 401
    assert b"2 attempt(s) left" in response.data


def test_full_transfer_journey(two_users):
    client = two_users
    # Step 1: enter recipient and amount.
    response = client.post("/transfer", data={"recipient": "699000002", "amount": "10000"},
                           follow_redirects=True)
    assert b"Confirm transfer" in response.data
    assert b"150 FCFA" in response.data           # fee
    assert b"10,150 FCFA" in response.data        # total
    # Step 2: confirm with PIN.
    response = client.post("/transfer/confirm", data={"pin": "4821"})
    assert b"Transfer successful" in response.data
    assert b"39,850 FCFA" in response.data        # 50,000 - 10,150
    # The transaction appears in the history.
    response = client.get("/history")
    assert b"Bob Tabi" in response.data
    assert b"-10,150 FCFA" in response.data


def test_transfer_with_insufficient_funds_does_not_reach_confirmation(two_users):
    response = two_users.post("/transfer", data={"recipient": "699000002", "amount": "50000"})
    assert response.status_code == 400
    assert b"Insufficient balance" in response.data
    assert b'value="50000"' in response.data      # typed amount kept


def test_wrong_pin_at_confirmation_sends_nothing(two_users):
    client = two_users
    client.post("/transfer", data={"recipient": "699000002", "amount": "1000"})
    response = client.post("/transfer/confirm", data={"pin": "0001"})
    assert response.status_code == 401
    assert b"Wrong PIN" in response.data
    assert b"50,000 FCFA" in client.get("/dashboard").data


def test_cancel_transfer_sends_nothing(two_users):
    client = two_users
    client.post("/transfer", data={"recipient": "699000002", "amount": "1000"})
    response = client.post("/transfer/cancel", follow_redirects=True)
    assert b"Transfer cancelled" in response.data
    assert b"50,000 FCFA" in response.data
    response = client.get("/transfer/confirm", follow_redirects=True)
    assert b"Start a transfer first" in response.data


def test_three_wrong_pins_at_confirmation_locks_and_logs_out(two_users):
    client = two_users
    client.post("/transfer", data={"recipient": "699000002", "amount": "1000"})
    client.post("/transfer/confirm", data={"pin": "0001"})
    client.post("/transfer/confirm", data={"pin": "0002"})
    response = client.post("/transfer/confirm", data={"pin": "0003"}, follow_redirects=True)
    assert b"account is now locked" in response.data
    response = login(client, "677000001", "4821")
    assert b"locked" in response.data


def test_logout_ends_session(two_users):
    client = two_users
    client.get("/logout")
    response = client.get("/dashboard", follow_redirects=True)
    assert b"Please log in first" in response.data
