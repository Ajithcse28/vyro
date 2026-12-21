from unittest.mock import patch

from app.extensions import db
from app.models import ContactMessage
from tests.conftest import extract_csrf_token, login_admin


def inquiry():
    msg = ContactMessage(name="Visitor Test", email="visitor@example.com",
                         subject="Item question", message="Which model is this?")
    db.session.add(msg)
    db.session.commit()
    return f"/admin/messages/{msg.id}/reply"


def test_reply_without_mail(app, client):
    app.config.update(MAIL_USERNAME="", MAIL_PASSWORD="")
    url = inquiry()
    assert client.get(url).status_code == 302
    login_admin(client)
    assert url.encode() in client.get("/admin/messages").data
    page = client.get(url)
    assert b"Hi Visitor," in page.data and b"Open in email app" in page.data
    assert b"Send reply" not in page.data
    assert client.post(url, data={"body": "Test"}).status_code == 400
    with patch("smtplib.SMTP") as smtp:
        response = client.post(url, data={"csrf_token": extract_csrf_token(page.data), "body": "Keep this draft"})
        smtp.assert_not_called()
        assert b"Keep this draft" in response.data
    assert not ContactMessage.query.one().is_read


def test_reply_targets_only_sender(app, client):
    app.config.update(MAIL_USERNAME="owner@example.com", MAIL_PASSWORD="example",
                      MAIL_PORT=587, MAIL_USE_TLS=True, MAIL_DEFAULT_SENDER="owner@example.com")
    url = inquiry()
    login_admin(client)
    data = {"csrf_token": extract_csrf_token(client.get(url).data), "body": "Here is the model.",
            "to": "someone@example.com"}
    with patch("smtplib.SMTP") as smtp:
        send = smtp.return_value.__enter__.return_value.send_message
        client.post(url, data=dict(data, body="  "))
        send.assert_not_called()
        send.return_value = {"visitor@example.com": (550, b"refused")}
        failed = client.post(url, data=data)
        assert b"Here is the model." in failed.data
        assert not ContactMessage.query.one().is_read
        send.return_value = {}
        assert client.post(url, data=data).status_code == 302
        msg = send.call_args.args[0]
        assert msg["To"] == "visitor@example.com"
        assert msg["Subject"] == "Re: Item question"
        assert msg.get_content().strip() == data["body"]
        assert ContactMessage.query.one().is_read
