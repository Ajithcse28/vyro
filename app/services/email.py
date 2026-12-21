"""Transactional email notification service using Python's standard SMTP library."""

from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app

from app.models import ContactMessage

PLACEHOLDER_PASSWORDS = {
    "",
    "your-16-char-gmail-app-password",
    "replace-with-gmail-app-password",
}


def _sanitize_header_value(value: str) -> str:
    """Strip CR/LF characters to prevent email header injection."""
    return value.replace("\r", " ").replace("\n", " ").strip()


def send_contact_notification(contact_message: ContactMessage) -> tuple[bool, str]:
    """
    Send a contact notification email via SMTP (Gmail TLS) to the VYRO owner.

    Returns:
        (True, status_message) only when SMTP server accepts the message.
        (False, error_summary) when unconfigured or SMTP delivery fails.
    """
    username = current_app.config.get("MAIL_USERNAME", "")
    default_sender = (current_app.config.get("MAIL_DEFAULT_SENDER") or username).strip()
    recipient = (
        current_app.config.get("CONTACT_RECIPIENT_EMAIL") or "itsmejeevs2418@gmail.com"
    ).strip()

    visitor_name = _sanitize_header_value(contact_message.name)
    visitor_email = _sanitize_header_value(contact_message.email)
    subject_line = _sanitize_header_value(contact_message.subject)
    submitted_at = (
        contact_message.created_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        if contact_message.created_at
        else "Unknown"
    )

    email_msg = EmailMessage()
    email_msg["Subject"] = f"[VYRO Contact] {subject_line}"
    email_msg["From"] = default_sender
    email_msg["To"] = recipient
    email_msg["Reply-To"] = f"{visitor_name} <{visitor_email}>"

    email_msg.set_content(
        "\n".join(
            [
                "New contact form submission on VYRO",
                "====================================",
                f"Name:            {visitor_name}",
                f"Email:           {visitor_email}",
                f"Subject:         {subject_line}",
                f"Submission Date: {submitted_at}",
                "",
                "Message:",
                contact_message.message,
                "",
                "---",
                "Reply directly to this email to respond to the visitor.",
            ]
        )
    )

    return _deliver(email_msg)


def mail_ready() -> bool:
    cfg = current_app.config
    return bool((cfg.get("MAIL_SERVER") or "").strip()
                and (cfg.get("MAIL_USERNAME") or "").strip()
                and (cfg.get("MAIL_PASSWORD") or "").strip() not in PLACEHOLDER_PASSWORDS
                and (cfg.get("MAIL_USE_TLS") or cfg.get("MAIL_PORT") == 465))


def send_contact_reply(contact: ContactMessage, body: str) -> tuple[bool, str]:
    from email_validator import validate_email, EmailNotValidError

    try:
        recipient = validate_email(contact.email, check_deliverability=False).normalized
    except EmailNotValidError:
        return False, "The contact email address is invalid."
    msg = EmailMessage()
    msg["To"] = recipient
    msg["From"] = current_app.config.get("MAIL_DEFAULT_SENDER") or current_app.config["MAIL_USERNAME"]
    msg["Subject"] = "Re: " + _sanitize_header_value(contact.subject)
    msg.set_content(body.strip())
    return _deliver(msg)


def _deliver(email_msg: EmailMessage) -> tuple[bool, str]:
    mail_server = (current_app.config.get("MAIL_SERVER") or "").strip()
    mail_port = int(current_app.config.get("MAIL_PORT") or 587)
    use_tls = bool(current_app.config.get("MAIL_USE_TLS", True))
    username = (current_app.config.get("MAIL_USERNAME") or "").strip()
    password = (current_app.config.get("MAIL_PASSWORD") or "").strip()
    if not mail_ready():
        current_app.logger.warning(
            "Contact email skipped: MAIL_USERNAME or MAIL_PASSWORD (Gmail App Password) is not configured."
        )
        return False, "SMTP credentials are not configured."

    try:
        context = ssl.create_default_context()
        if mail_port == 465:
            with smtplib.SMTP_SSL(mail_server, mail_port, timeout=15, context=context) as server:
                server.ehlo()
                server.login(username, password)
                refused = server.send_message(email_msg)
        else:
            with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
                server.ehlo()
                if use_tls:
                    server.starttls(context=context)
                    server.ehlo()
                server.login(username, password)
                refused = server.send_message(email_msg)

        if refused:
            current_app.logger.error(
                "SMTP server refused contact email delivery for recipient(s): %s",
                list(refused.keys()),
            )
            return False, "SMTP server refused recipient."
    except smtplib.SMTPAuthenticationError:
        current_app.logger.error(
            "SMTP authentication failed for MAIL_USERNAME=%s. Verify Gmail App Password.",
            username,
        )
        return False, "SMTP authentication failed."
    except (smtplib.SMTPException, OSError) as exc:
        # Log exception type only; never risk logging sensitive credentials
        current_app.logger.error(
            "Contact email delivery failed with %s while connecting to %s:%s.",
            type(exc).__name__,
            mail_server,
            mail_port,
        )
        return False, f"SMTP error: {type(exc).__name__}"

    return True, "Email notification accepted by SMTP server."
