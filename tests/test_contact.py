"""Tests for VYRO contact form validation, database persistence, and Gmail SMTP notification."""

import logging
import smtplib

from app.models import ContactMessage
from tests.conftest import extract_csrf_token


def test_contact_form_validation_rejects_bad_inputs(app, client):
    page = client.get("/contact")
    token = extract_csrf_token(page.data)

    bad_resp = client.post(
        "/contact",
        data={
            "csrf_token": token,
            "name": "A",
            "email": "not-an-email",
            "subject": "Hi",
            "message": "short",
        },
    )
    assert bad_resp.status_code == 200
    with app.app_context():
        assert ContactMessage.query.count() == 0


def test_contact_form_saves_to_db_and_sends_smtp_email(app, client, monkeypatch):
    sent_records = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            self.host = host
            self.port = port
            self.timeout = timeout
            self.tls_started = False
            self.logged_in = None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def ehlo(self):
            return (250, b"ok")

        def starttls(self, context=None):
            self.tls_started = True
            return (220, b"ready")

        def login(self, user, password):
            self.logged_in = (user, password)
            return (235, b"auth ok")

        def send_message(self, msg):
            sent_records.append(
                {
                    "host": self.host,
                    "port": self.port,
                    "tls": self.tls_started,
                    "login": self.logged_in,
                    "msg": msg,
                }
            )
            return {}

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    app.config.update(
        MAIL_SERVER="smtp.gmail.com",
        MAIL_PORT=587,
        MAIL_USE_TLS=True,
        MAIL_USERNAME="itsmejeevs2418@gmail.com",
        MAIL_PASSWORD="abcd efgh ijkl mnop",
        MAIL_DEFAULT_SENDER="itsmejeevs2418@gmail.com",
        CONTACT_RECIPIENT_EMAIL="itsmejeevs2418@gmail.com",
    )

    page = client.get("/contact")
    token = extract_csrf_token(page.data)

    resp = client.post(
        "/contact",
        data={
            "csrf_token": token,
            "name": "Arjun Kumar",
            "email": "arjun@example.com",
            "subject": "Power Bank Compatibility Question",
            "message": "Does this power bank support 18W fast charging on standard USB-C phones?",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Your message has been sent successfully to VYRO." in resp.data.decode("utf-8")

    with app.app_context():
        msg = ContactMessage.query.first()
        assert msg is not None
        assert msg.name == "Arjun Kumar"
        assert msg.email == "arjun@example.com"
        assert msg.is_read is False

    assert len(sent_records) == 1
    record = sent_records[0]
    assert record["host"] == "smtp.gmail.com"
    assert record["port"] == 587
    assert record["tls"] is True
    assert record["login"] == ("itsmejeevs2418@gmail.com", "abcd efgh ijkl mnop")

    email_msg = record["msg"]
    assert email_msg["To"] == "itsmejeevs2418@gmail.com"
    assert email_msg["Reply-To"] == "Arjun Kumar <arjun@example.com>"
    assert "Power Bank Compatibility Question" in email_msg["Subject"]
    body = email_msg.get_content()
    assert "Arjun Kumar" in body
    assert "arjun@example.com" in body
    assert "Submission Date:" in body
    assert "Does this power bank support 18W fast charging" in body


def test_contact_form_keeps_db_record_when_smtp_fails_and_hides_password(
    app, client, monkeypatch, caplog
):
    secret_pw = "super-secret-app-pw-1234"

    class FailingSMTP:
        def __init__(self, host, port, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def ehlo(self):
            return (250, b"ok")

        def starttls(self, context=None):
            return (220, b"ready")

        def login(self, user, password):
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")

    monkeypatch.setattr(smtplib, "SMTP", FailingSMTP)
    app.config.update(
        MAIL_SERVER="smtp.gmail.com",
        MAIL_PORT=587,
        MAIL_USE_TLS=True,
        MAIL_USERNAME="itsmejeevs2418@gmail.com",
        MAIL_PASSWORD=secret_pw,
        MAIL_DEFAULT_SENDER="itsmejeevs2418@gmail.com",
    )

    page = client.get("/contact")
    token = extract_csrf_token(page.data)

    with caplog.at_level(logging.ERROR):
        resp = client.post(
            "/contact",
            data={
                "csrf_token": token,
                "name": "Priya Nair",
                "email": "priya@example.com",
                "subject": "Order Question",
                "message": "Please share cable support details for Xiaomi 20000mAh power bank.",
            },
            follow_redirects=True,
        )

    assert resp.status_code == 200
    assert (
        "Your message has been saved, but email notification could not be sent."
        in resp.data.decode("utf-8")
    )
    assert secret_pw not in caplog.text

    with app.app_context():
        saved = ContactMessage.query.filter_by(email="priya@example.com").first()
        assert saved is not None
        assert saved.subject == "Order Question"


def test_contact_form_unconfigured_smtp_does_not_claim_email_sent(app, client):
    app.config.update(MAIL_USERNAME="", MAIL_PASSWORD="")
    page = client.get("/contact")
    token = extract_csrf_token(page.data)

    resp = client.post(
        "/contact",
        data={
            "csrf_token": token,
            "name": "Vikram",
            "email": "vikram@example.com",
            "subject": "Feedback",
            "message": "Clean dark navy interface and clear affiliate disclosure.",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert (
        "Your message has been saved, but email notification could not be sent."
        in resp.data.decode("utf-8")
    )
    with app.app_context():
        assert ContactMessage.query.filter_by(email="vikram@example.com").count() == 1
