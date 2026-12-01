"""Authentication, sessions and role-based access control."""
from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.models import RevokedToken, User
from app.security import create_access_token
from tests.conftest import FINANCIALS, PASSWORD, error_code, register


# --------------------------------------------------------------------------- registration
def test_successful_borrower_registration(client, db):
    body = register(client, "BORROWER", email="Asha.Rao@Setora.Example", full_name="  Asha   Rao ")
    assert body["user"]["role"] == "BORROWER"
    assert body["user"]["email"] == "asha.rao@setora.example"   # stored lower-case
    assert body["user"]["full_name"] == "Asha Rao"
    assert body["user"]["profile_completed"] is False
    assert body["token_type"] == "bearer" and body["access_token"]
    user = db.execute(select(User)).scalar_one()
    assert user.role == "BORROWER" and user.terms_accepted_at is not None


def test_successful_investor_registration(client):
    body = register(client, "INVESTOR")
    assert body["user"]["role"] == "INVESTOR"


def test_password_is_hashed_never_stored_in_plaintext(client, db):
    register(client, "BORROWER")
    stored = db.execute(select(User.password_hash)).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


def test_duplicate_email_is_rejected(client, new_client):
    register(client, "BORROWER", email="same@setora.example")
    response = new_client().post(
        "/api/auth/register",
        json={"full_name": "Other Person", "email": "SAME@setora.example", "password": PASSWORD,
              "role": "INVESTOR", "accept_terms": True},
    )
    assert response.status_code == 409
    assert error_code(response) == "email_already_registered"


@pytest.mark.parametrize("email", ["not-an-email", "missing@domain", "@setora.example", ""])
def test_invalid_email_is_rejected(client, email):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "Test Person", "email": email, "password": PASSWORD,
              "role": "BORROWER", "accept_terms": True},
    )
    assert response.status_code == 422
    assert error_code(response) == "validation_error"
    assert any(d["field"] == "email" for d in response.json()["error"]["details"])


@pytest.mark.parametrize("password", ["short1", "onlyletters", "1234567890"])
def test_weak_password_is_rejected(client, password):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "Test Person", "email": "weak@setora.example", "password": password,
              "role": "BORROWER", "accept_terms": True},
    )
    assert response.status_code == 422
    assert any(d["field"] == "password" for d in response.json()["error"]["details"])


def test_terms_must_be_accepted(client):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "Test Person", "email": "terms@setora.example", "password": PASSWORD,
              "role": "BORROWER", "accept_terms": False},
    )
    assert response.status_code == 422


def test_unknown_role_is_rejected(client):
    response = client.post(
        "/api/auth/register",
        json={"full_name": "Test Person", "email": "admin@setora.example", "password": PASSWORD,
              "role": "ADMIN", "accept_terms": True},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------- login
def test_successful_login(client, new_client):
    register(client, "INVESTOR", email="login@setora.example")
    other = new_client()
    response = other.post("/api/auth/login", json={"email": "LOGIN@setora.example", "password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["user"]["role"] == "INVESTOR"
    cookie = response.headers["set-cookie"].lower()
    assert "setora_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie


def test_incorrect_password(client, new_client):
    register(client, "BORROWER", email="pw@setora.example")
    response = new_client().post("/api/auth/login", json={"email": "pw@setora.example", "password": "Wrong-pass1"})
    assert response.status_code == 401
    assert error_code(response) == "invalid_credentials"


def test_invalid_login_unknown_email_gives_same_error(client):
    response = client.post("/api/auth/login", json={"email": "nobody@setora.example", "password": PASSWORD})
    assert response.status_code == 401
    assert error_code(response) == "invalid_credentials"   # does not reveal whether the email exists


# --------------------------------------------------------------------------- sessions
def test_session_persists_across_requests(client):
    register(client, "BORROWER", email="stay@setora.example")
    for _ in range(3):   # the cookie alone keeps the user logged in, as after a page refresh
        response = client.get("/api/auth/me")
        assert response.status_code == 200
        assert response.json()["email"] == "stay@setora.example"


def test_bearer_token_is_accepted(client, new_client):
    token = register(client, "BORROWER")["access_token"]
    response = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_logout_invalidates_the_session(client, new_client, db):
    token = register(client, "BORROWER")["access_token"]
    assert client.post("/api/auth/logout").status_code == 200
    assert db.execute(select(RevokedToken)).scalar_one().jti

    # The browser no longer has the cookie ...
    assert client.get("/api/auth/me").status_code == 401
    # ... and the old token is refused even if someone kept a copy of it.
    response = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert error_code(response) == "token_revoked"


def test_expired_token_is_rejected(client, new_client, db):
    register(client, "BORROWER")
    user = db.execute(select(User)).scalar_one()
    token, _ = create_access_token(user, expires_in=timedelta(seconds=-5))
    response = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert error_code(response) == "token_expired"


def test_tampered_token_is_rejected(client, new_client):
    token = register(client, "BORROWER")["access_token"]
    header, payload, signature = token.split(".")
    forged = ".".join([header, payload, signature[:-2] + ("AA" if signature[-2:] != "AA" else "BB")])
    response = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401
    assert error_code(response) == "invalid_token"


# --------------------------------------------------------------------------- authorisation
PROTECTED = [
    ("get", "/api/auth/me"),
    ("post", "/api/auth/logout"),
    ("get", "/api/borrower/profile"),
    ("get", "/api/borrower/applications"),
    ("post", "/api/borrower/applications"),
    ("get", "/api/borrower/repayments"),
    ("get", "/api/investor/profile"),
    ("get", "/api/investor/marketplace"),
    ("get", "/api/investor/allocations"),
    ("get", "/api/investor/history"),
    ("post", "/api/matching/run"),
    ("get", "/api/audit/events"),
]


@pytest.mark.parametrize("method,path", PROTECTED)
def test_unauthenticated_access_to_protected_endpoints(client, method, path):
    response = getattr(client, method)(path)
    assert response.status_code == 401
    assert error_code(response) == "not_authenticated"


@pytest.mark.parametrize(
    "method,path",
    [("get", "/api/investor/profile"), ("get", "/api/investor/marketplace"),
     ("get", "/api/investor/allocations"), ("get", "/api/investor/history"),
     ("post", "/api/matching/run"), ("patch", "/api/investor/capital")],
)
def test_borrower_cannot_use_investor_only_apis(borrower, method, path):
    response = getattr(borrower, method)(path)
    assert response.status_code == 403
    assert error_code(response) == "wrong_role"


@pytest.mark.parametrize(
    "method,path",
    [("get", "/api/borrower/profile"), ("get", "/api/borrower/applications"),
     ("post", "/api/borrower/applications"), ("get", "/api/borrower/repayments")],
)
def test_investor_cannot_use_borrower_only_apis(make_investor, method, path):
    response = getattr(make_investor(), method)(path)
    assert response.status_code == 403
    assert error_code(response) == "wrong_role"


def test_role_cannot_be_changed_from_the_client(borrower, db):
    """Sending a role in a later request changes nothing: the role lives in the database."""
    response = borrower.put("/api/borrower/profile", json={**FINANCIALS, "role": "INVESTOR"})
    assert response.status_code == 200
    assert borrower.get("/api/auth/me").json()["role"] == "BORROWER"
    assert borrower.get("/api/investor/marketplace").status_code == 403
    assert db.execute(select(User.role)).scalar_one() == "BORROWER"


def test_role_claim_inside_a_token_is_not_trusted(borrower, new_client, db):
    """Even a validly signed token claiming another role is authorised by the database role."""
    user = db.execute(select(User)).scalar_one()
    user.role = "INVESTOR"            # only in memory: what a forged claim would look like
    token, _ = create_access_token(user)
    db.rollback()
    response = new_client().get("/api/investor/marketplace", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
