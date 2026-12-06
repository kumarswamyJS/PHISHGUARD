from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import urlencode

from .config import settings


class MailDeliveryUnavailable(Exception):
    pass


def send_reset_email(email: str, token: str) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise MailDeliveryUnavailable
    link = settings.reset_url + "?" + urlencode({"email": email, "token": token})
    message = EmailMessage()
    message["Subject"] = "Reset your PHISHGUARD password"
    message["From"] = settings.smtp_from
    message["To"] = email
    message.set_content(
        f"A password reset was requested. Use this one-time link within {settings.reset_ttl_minutes} minutes:\n\n"
        f"{link}\n\nIf you did not request this, ignore this message."
    )
    try:
        if settings.smtp_ssl:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=15, context=ssl.create_default_context()) as smtp:
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls(context=ssl.create_default_context())
                smtp.ehlo()
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        # Never log the reset token or URL.
        raise MailDeliveryUnavailable from exc
