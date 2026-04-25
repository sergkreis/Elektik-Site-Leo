"""SMTP email dispatch with attachments.

Uses the standard library smtplib + email.message.EmailMessage — no extra deps.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from typing import Iterable

from config import settings

logger = logging.getLogger(__name__)


def send_contact_email(
    subject: str,
    body_text: str,
    body_html: str,
    reply_to: str | None = None,
    attachments: Iterable[tuple[str, bytes, str]] = (),
) -> None:
    """Send a contact-form email to the configured recipient.

    Parameters
    ----------
    subject : str
        Email subject line.
    body_text : str
        Plain-text body.
    body_html : str
        HTML body.
    reply_to : str | None
        Address to set as Reply-To (so replying goes to the form submitter).
    attachments : Iterable[(filename, content_bytes, mime_type)]
        Optional file attachments.

    Raises
    ------
    RuntimeError
        If email delivery is not configured.
    smtplib.SMTPException
        If SMTP delivery fails.
    """
    if not settings.email_enabled:
        raise RuntimeError("Email is not configured — check SMTP_* env vars")

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = formataddr((settings.mail_from_name, settings.mail_from))
    msg["To"] = settings.mail_to
    msg["Message-ID"] = make_msgid(domain=settings.mail_from.split("@")[-1] or "eltelielektriker.de")
    if reply_to:
        msg["Reply-To"] = reply_to

    msg.set_content(body_text)
    msg.add_alternative(body_html, subtype="html")

    for filename, content, mime_type in attachments:
        maintype, _, subtype = mime_type.partition("/")
        if not maintype or not subtype:
            maintype, subtype = "application", "octet-stream"
        msg.add_attachment(
            content,
            maintype=maintype,
            subtype=subtype,
            filename=filename,
        )

    context = ssl.create_default_context()
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=30) as smtp:
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as smtp:
            smtp.ehlo()
            if settings.smtp_use_tls:
                smtp.starttls(context=context)
                smtp.ehlo()
            smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(msg)

    logger.info("Email sent to %s (subject=%r)", settings.mail_to, subject)
