"""Sending e-mail.

Works with any e-mail provider that offers SMTP (Outlook, Brevo, Mailtrap, Gmail, a school server...).
Put these in .env:

    SMTP_HOST=smtp.office365.com     the provider's SMTP server
    SMTP_PORT=587                    587 = STARTTLS (most providers), 465 = SSL
    SMTP_USER=you@outlook.com        the login
    SMTP_PASSWORD=...                the password or app password
    MAIL_FROM=you@outlook.com        optional, the sender shown (defaults to SMTP_USER)

GMAIL_ADDRESS + GMAIL_APP_PASSWORD still work as a shortcut for Gmail.

With nothing set, nothing leaves your computer: each e-mail is saved as an .html file in data/outbox/
(open it in a browser to read it). Good for development and demos without any e-mail account.
"""

import logging
import os
import re
import smtplib
import ssl
import time
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

log = logging.getLogger("twenty.mailer")
OUTBOX = Path(__file__).resolve().parents[1] / "data" / "outbox"


class MailError(Exception):
    pass


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def smtp_settings() -> dict | None:
    """The SMTP account from .env, or None if there isn't one."""
    if _env("SMTP_HOST"):
        user = _env("SMTP_USER")
        return {"host": _env("SMTP_HOST"), "port": int(_env("SMTP_PORT") or 587), "user": user,
                "password": _env("SMTP_PASSWORD"), "sender": _env("MAIL_FROM") or user}
    if _env("GMAIL_ADDRESS") and _env("GMAIL_APP_PASSWORD"):
        return {"host": "smtp.gmail.com", "port": 465, "user": _env("GMAIL_ADDRESS"),
                "password": _env("GMAIL_APP_PASSWORD").replace(" ", ""), "sender": _env("GMAIL_ADDRESS")}
    return None


def mode() -> str:
    """'smtp' when an e-mail account is set up, otherwise 'outbox'."""
    return "smtp" if smtp_settings() else "outbox"


def send(to: str, subject: str, text: str, html: str | None = None) -> str:
    """Send the e-mail (or save it to the outbox). Returns where it went."""
    cfg = smtp_settings()
    if not cfg:
        return _save_to_outbox(to, subject, text, html)
    msg = EmailMessage()
    msg["From"] = formataddr(("Twenty Questions", cfg["sender"] or "no-reply@localhost"))
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        if cfg["port"] == 465:
            server = smtplib.SMTP_SSL(cfg["host"], 465, context=ssl.create_default_context(), timeout=30)
        else:
            server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=30)
            server.ehlo()
            if server.has_extn("starttls"):
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
        with server:
            if cfg["user"] and cfg["password"]:
                server.login(cfg["user"], cfg["password"])
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        raise MailError("The e-mail server refused the login. Check SMTP_USER and SMTP_PASSWORD.") from None
    except (smtplib.SMTPException, OSError) as error:
        raise MailError(f"The e-mail server did not accept the e-mail ({type(error).__name__}).") from None
    return f"sent through {cfg['host']}"


def _save_to_outbox(to: str, subject: str, text: str, html: str | None) -> str:
    OUTBOX.mkdir(parents=True, exist_ok=True)
    name = f"{time.strftime('%Y%m%d-%H%M%S')}-{re.sub(r'[^a-z0-9]+', '_', to.lower())}.html"
    body = html or "<pre>" + text.replace("&", "&amp;").replace("<", "&lt;") + "</pre>"
    page = (f"<!doctype html><meta charset='utf-8'><title>{subject}</title>"
            f"<p style='font:13px monospace;color:#666'>To: {to}<br>Subject: {subject}</p><hr>{body}")
    path = OUTBOX / name
    path.write_text(page, encoding="utf-8")
    log.warning("No e-mail account in .env, so the e-mail was saved to %s", path)
    return f"saved to {path}"
