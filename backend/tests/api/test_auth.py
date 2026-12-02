"""Tests for authentication endpoints."""
from fastapi.testclient import TestClient


def test_register_and_login(client: TestClient):
    # Register
    reg_res = client.post(
        "/auth/register",
        json={"email": "writer@example.com", "password": "supersecretpassword"},
    )
    assert reg_res.status_code == 201
    user_data = reg_res.json()
    assert user_data["email"] == "writer@example.com"
    assert "id" in user_data

    # Duplicate email error
    dup_res = client.post(
        "/auth/register",
        json={"email": "writer@example.com", "password": "supersecretpassword"},
    )
    assert dup_res.status_code == 400

    # Login
    login_res = client.post(
        "/auth/login",
        json={"email": "writer@example.com", "password": "supersecretpassword"},
    )
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert "access_token" in token_data
    assert token_data["token_type"] == "bearer"

    # Invalid login
    bad_login = client.post(
        "/auth/login",
        json={"email": "writer@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Two-step verification (OTP: 123456)
    login_otp_ok = client.post(
        "/auth/login",
        json={"email": "writer@example.com", "password": "supersecretpassword", "otp": "123456"},
    )
    assert login_otp_ok.status_code == 200

    login_otp_bad = client.post(
        "/auth/login",
        json={"email": "writer@example.com", "password": "supersecretpassword", "otp": "000000"},
    )
    assert login_otp_bad.status_code == 400

    # Standalone verify-otp endpoint
    otp_ok = client.post("/auth/verify-otp", json={"otp": "123456"})
    assert otp_ok.status_code == 200
    assert otp_ok.json()["valid"] is True

    otp_bad = client.post("/auth/verify-otp", json={"otp": "999999"})
    assert otp_bad.status_code == 400


def test_real_email_otp_webhook_flow(client: TestClient, monkeypatch):
    from app.core.config import settings
    from app.services import otp_service

    sent_payloads = []

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"ok": True, "sent": True}

    def fake_post(url, json=None, headers=None, follow_redirects=False, timeout=None):
        assert follow_redirects is True
        sent_payloads.append({"url": url, "json": json})
        return FakeResponse()

    monkeypatch.setattr(settings, "OTP_WEBHOOK_URL", "https://script.google.com/macros/s/fake/exec")
    monkeypatch.setattr(settings, "OTP_WEBHOOK_SECRET", "my_secret")
    monkeypatch.setattr(otp_service.httpx, "post", fake_post)

    # 1. Request registration OTP
    r_send = client.post(
        "/auth/send-otp",
        json={"email": "newauthor@example.com", "purpose": "register", "name": "New Author"},
    )
    assert r_send.status_code == 200
    assert r_send.json()["delivery"] == "email"
    assert len(sent_payloads) == 1
    reg_otp = sent_payloads[0]["json"]["otp"]
    assert len(reg_otp) == 6 and reg_otp.isdigit()
    assert sent_payloads[0]["json"]["secret"] == "my_secret"

    # 2. Hardcoded 123456 must NOT work when webhook is active
    r_bad_reg = client.post(
        "/auth/register",
        json={"email": "newauthor@example.com", "password": "password123", "otp": "123456"},
    )
    assert r_bad_reg.status_code == 400

    # 3. Valid email OTP registers the user
    r_reg = client.post(
        "/auth/register",
        json={"email": "newauthor@example.com", "password": "password123", "otp": reg_otp},
    )
    assert r_reg.status_code == 201

    # 4. Wrong password on login send-otp fails without sending email
    r_bad_pw = client.post(
        "/auth/send-otp",
        json={"email": "newauthor@example.com", "password": "wrong", "purpose": "login"},
    )
    assert r_bad_pw.status_code == 401
    assert len(sent_payloads) == 1

    # 5. Correct password sends login OTP
    r_login_send = client.post(
        "/auth/send-otp",
        json={"email": "newauthor@example.com", "password": "password123", "purpose": "login"},
    )
    assert r_login_send.status_code == 200
    assert len(sent_payloads) == 2
    login_otp = sent_payloads[1]["json"]["otp"]

    # 6. Hardcoded 123456 fails for real user login
    r_bad_login = client.post(
        "/auth/login",
        json={"email": "newauthor@example.com", "password": "password123", "otp": "123456"},
    )
    assert r_bad_login.status_code == 400

    # 7. Real email OTP logs in and issues JWT
    r_login = client.post(
        "/auth/login",
        json={"email": "newauthor@example.com", "password": "password123", "otp": login_otp},
    )
    assert r_login.status_code == 200
    assert "access_token" in r_login.json()

    # 8. Reusing consumed OTP fails
    r_reuse = client.post(
        "/auth/login",
        json={"email": "newauthor@example.com", "password": "password123", "otp": login_otp},
    )
    assert r_reuse.status_code == 400

    # 9. Webhook 403 / error must NEVER leak OTP_WEBHOOK_URL to client
    def fake_403(url, json=None, headers=None, follow_redirects=False, timeout=None):
        class ErrResp:
            status_code = 403
        return ErrResp()

    monkeypatch.setattr(settings, "OTP_WEBHOOK_URL", "https://script.google.com/macros/s/TOP_SECRET_WEBHOOK_ID/exec")
    monkeypatch.setattr(otp_service.httpx, "post", fake_403)
    r_err = client.post(
        "/auth/send-otp",
        json={"email": "secretcheck@example.com", "purpose": "register"},
    )
    assert r_err.status_code == 502
    assert "script.google.com" not in r_err.json()["detail"]
    assert "TOP_SECRET_WEBHOOK_ID" not in r_err.json()["detail"]

    # 10. Non-JSON HTML response (e.g. Google login page) must fail with 502, NOT falsely report success
    def fake_html_200(url, json=None, headers=None, follow_redirects=False, timeout=None):
        class HtmlResp:
            status_code = 200
            text = "<html><body>Sign in - Google Accounts</body></html>"
            url = type("U", (), {"host": "accounts.google.com"})()

            def json(self):
                raise ValueError("Not JSON")

        return HtmlResp()

    monkeypatch.setattr(otp_service.httpx, "post", fake_html_200)
    r_html = client.post(
        "/auth/send-otp",
        json={"email": "htmlcheck@example.com", "purpose": "register"},
    )
    assert r_html.status_code == 502



