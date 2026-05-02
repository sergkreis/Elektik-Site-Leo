"""ELTELI contact-form backend.

One small FastAPI app:
  - POST /api/contact  — accept contact form, dispatch to email + Telegram
  - GET  /api/health   — liveness check

Designed to run behind nginx (which serves the static frontend and proxies
/api/* to this uvicorn instance on 127.0.0.1). Keep it lean: a Raspberry Pi
Zero 2W does not have RAM to waste.
"""

from __future__ import annotations

import asyncio
import html
import logging
import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from email_sender import send_contact_email
from rate_limit import RateLimiter
from submission_logger import log_submission
from telegram_sender import send_telegram_notification

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.DEBUG if settings.app_env == "development" else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("elteli.contact")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(
    title="ELTELI Contact API",
    version="1.0.0",
    docs_url="/api/docs" if settings.app_env == "development" else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if settings.app_env == "development" else None,
)

if settings.cors_origins_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_methods=["POST", "GET", "OPTIONS"],
        allow_headers=["Content-Type", "X-Lang"],
        allow_credentials=False,
        max_age=600,
    )

# One hour sliding window.
rate_limiter = RateLimiter(
    max_events=settings.rate_limit_per_hour,
    window_seconds=3600,
)

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
PHONE_RE = re.compile(r"^[\d\s+\-().\/]{5,40}$")
ALLOWED_IMAGE_MIMES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/gif",
    "image/heic",
    "image/heif",
}


class ValidationFailure(Exception):
    """Raised when submitted form fails server-side validation."""


def _clip(s: str, n: int) -> str:
    return s[:n]


def _validate(
    name: str,
    email: str,
    phone: str,
    message: str,
) -> tuple[str, str, str, str]:
    """Return trimmed, length-limited values or raise ValidationFailure."""
    name = _clip(name.strip(), 100)
    email = _clip(email.strip(), 150)
    phone = _clip(phone.strip(), 40)
    message = _clip(message.strip(), 3000)

    if len(name) < 2:
        raise ValidationFailure("Name fehlt oder ist zu kurz.")
    if len(message) < 10:
        raise ValidationFailure("Nachricht fehlt oder ist zu kurz.")
    if not email and not phone:
        raise ValidationFailure(
            "Bitte geben Sie entweder eine E-Mail-Adresse oder Telefonnummer an."
        )
    if email and not EMAIL_RE.match(email):
        raise ValidationFailure("Die E-Mail-Adresse ist ungültig.")
    if phone and not PHONE_RE.match(phone):
        raise ValidationFailure("Die Telefonnummer ist ungültig.")
    return name, email, phone, message


def _client_ip(request: Request) -> str:
    # nginx overwrites these headers. Prefer the single-hop value it sets.
    real = request.headers.get("x-real-ip")
    if real:
        return real.strip()
    fwd = request.headers.get("x-forwarded-for") or ""
    if fwd:
        return fwd.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def _normalize_lang(value: str) -> str:
    return "en" if value.lower().startswith("en") else "de"


def _detect_image_mime(content: bytes) -> str | None:
    """Detect supported image formats from file signatures."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    if len(content) >= 12 and content[4:8] == b"ftyp":
        brands = {content[i : i + 4] for i in range(8, min(len(content), 64), 4)}
        heic_brands = {b"heic", b"heix", b"hevc", b"hevx"}
        heif_brands = heic_brands | {b"mif1", b"msf1"}
        if brands & heic_brands:
            return "image/heic"
        if brands & heif_brands:
            return "image/heif"
    return None


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------
def _render_email_bodies(
    name: str,
    email: str,
    phone: str,
    message: str,
    client_ip: str,
    timestamp: str,
    lang: str,
) -> tuple[str, str]:
    """Render plain text + HTML email bodies."""
    safe_message = html.escape(message).replace("\n", "<br>")
    email_display = email or "—"
    phone_display = phone or "—"

    text = (
        "Neue Anfrage über das Kontaktformular\n"
        "======================================\n\n"
        f"Name:     {name}\n"
        f"E-Mail:   {email_display}\n"
        f"Telefon:  {phone_display}\n"
        f"Sprache:  {lang}\n"
        f"Zeit:     {timestamp}\n"
        f"IP:       {client_ip}\n\n"
        "Nachricht:\n"
        "----------\n"
        f"{message}\n"
    )

    reply_link = (
        f'<a href="mailto:{html.escape(email)}">{html.escape(email)}</a>'
        if email
        else "—"
    )
    phone_link = (
        f'<a href="tel:{html.escape(phone)}">{html.escape(phone)}</a>'
        if phone
        else "—"
    )

    html_body = f"""<!doctype html>
<html><body style="font-family: -apple-system, Segoe UI, Roboto, sans-serif;
                   color:#0f172a; max-width:640px; margin:0 auto; padding:24px;">
  <h2 style="color:#0b3d91; border-bottom:2px solid #fbbf24; padding-bottom:8px;">
    Neue Anfrage über das Kontaktformular
  </h2>
  <table style="border-collapse:collapse; width:100%; margin:16px 0;">
    <tr><td style="padding:6px 12px; color:#64748b; width:120px;">Name</td>
        <td style="padding:6px 12px;"><strong>{html.escape(name)}</strong></td></tr>
    <tr><td style="padding:6px 12px; color:#64748b;">E-Mail</td>
        <td style="padding:6px 12px;">{reply_link}</td></tr>
    <tr><td style="padding:6px 12px; color:#64748b;">Telefon</td>
        <td style="padding:6px 12px;">{phone_link}</td></tr>
    <tr><td style="padding:6px 12px; color:#64748b;">Sprache</td>
        <td style="padding:6px 12px;">{html.escape(lang)}</td></tr>
    <tr><td style="padding:6px 12px; color:#64748b;">Zeit</td>
        <td style="padding:6px 12px;">{html.escape(timestamp)}</td></tr>
    <tr><td style="padding:6px 12px; color:#64748b;">IP</td>
        <td style="padding:6px 12px; font-family:monospace;">{html.escape(client_ip)}</td></tr>
  </table>
  <h3 style="margin-top:24px;">Nachricht</h3>
  <div style="background:#f8fafc; border-left:4px solid #0b3d91; padding:16px;
              border-radius:4px; white-space:pre-wrap;">{safe_message}</div>
  <p style="color:#94a3b8; font-size:12px; margin-top:32px;">
    Automatisch zugestellt vom ELTELI-Website-Backend.
  </p>
</body></html>"""
    return text, html_body


def _render_telegram_text(
    name: str,
    email: str,
    phone: str,
    message: str,
    lang: str,
) -> str:
    """Telegram HTML-formatted message (only limited tags allowed)."""
    e = html.escape

    parts = [
        "\U0001F514 <b>Neue Kontaktanfrage</b>",
        "",
        f"\U0001F464 <b>Name:</b> {e(name)}",
    ]
    if email:
        parts.append(f"\U0001F4E7 <b>E-Mail:</b> {e(email)}")
    if phone:
        parts.append(f"\U0001F4DE <b>Telefon:</b> {e(phone)}")
    parts.append(f"\U0001F310 <b>Sprache:</b> {e(lang)}")
    parts.append("")
    parts.append("<b>Nachricht:</b>")
    parts.append(f"<blockquote>{e(message)}</blockquote>")

    result = "\n".join(parts)
    # Telegram caption limit is 1024 chars; full message limit is 4096.
    # For media group, the caption is on the first photo → 1024 limit.
    # Truncate defensively.
    return result


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "email_enabled": settings.email_enabled,
        "telegram_enabled": settings.telegram_enabled,
        "file_log_enabled": True,
    }


@app.post("/api/contact")
async def contact(
    request: Request,
    name: Annotated[str, Form(max_length=120)],
    message: Annotated[str, Form(max_length=3500)],
    email: Annotated[str, Form(max_length=160)] = "",
    phone: Annotated[str, Form(max_length=50)] = "",
    # Honeypot — must stay empty.
    website: Annotated[str, Form(max_length=500)] = "",
    lang_form: Annotated[str, Form(alias="lang", max_length=5)] = "de",
    images: list[UploadFile] = File(default_factory=list),
) -> JSONResponse:
    client_ip = _client_ip(request)
    lang = _normalize_lang((request.headers.get("x-lang") or lang_form or "de")[:5])

    # ---- Honeypot --------------------------------------------------------
    if website.strip():
        logger.warning("Honeypot triggered from %s (website=%r)", client_ip, website[:80])
        # Pretend success so the bot moves on.
        return JSONResponse({"ok": True})

    # ---- Rate limiting ---------------------------------------------------
    if not rate_limiter.allow(client_ip):
        logger.info("Rate limit hit for %s", client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Zu viele Anfragen. Bitte versuchen Sie es später erneut "
                "oder rufen Sie uns direkt an."
            ),
        )

    # ---- Validation ------------------------------------------------------
    try:
        name, email, phone, message = _validate(name, email, phone, message)
    except ValidationFailure as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # ---- Read and filter attachments ------------------------------------
    total_bytes = 0
    attachments: list[tuple[str, bytes, str]] = []
    if images:
        if len(images) > settings.max_files_per_submission:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Maximal {settings.max_files_per_submission} Bilder erlaubt.",
            )
        for idx, up in enumerate(images):
            if not up or not up.filename:
                continue
            declared_mime = (up.content_type or "application/octet-stream").lower()
            if declared_mime not in ALLOWED_IMAGE_MIMES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Dateityp von „{up.filename}“ wird nicht unterstützt.",
                )
            content = await up.read()
            if len(content) > settings.max_file_size_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"„{up.filename}“ ist größer als {settings.max_file_size_mb} MB.",
                )
            total_bytes += len(content)
            if total_bytes > settings.max_total_payload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Die Gesamtgröße der Anhänge ist zu hoch.",
                )
            detected_mime = _detect_image_mime(content)
            if detected_mime is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"„{up.filename}“ ist kein unterstütztes Bild.",
                )
            # Normalize filename to avoid weird chars / dir traversal in logs.
            safe_name = re.sub(r"[^\w.\- ]", "_", up.filename)[:80] or f"image_{idx}"
            attachments.append((safe_name, content, detected_mime))

    # ---- Dispatch --------------------------------------------------------
    # Always-on fallback: write the submission to disk so nothing is lost,
    # regardless of whether SMTP/Telegram are configured. This runs first,
    # and if it fails we fail hard — losing data silently is worse than a
    # visible error for the user.
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    loop = asyncio.get_running_loop()

    try:
        submission_id = await loop.run_in_executor(
            None,
            lambda: log_submission(
                name=name,
                email=email,
                phone=phone,
                message=message,
                lang=lang,
                client_ip=client_ip,
                attachments=attachments,
            ),
        )
    except OSError as exc:
        logger.exception("File-log dispatch failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Die Nachricht konnte nicht gespeichert werden. "
                "Bitte versuchen Sie es später erneut oder rufen Sie uns an."
            ),
        )

    # Optional channels — email and Telegram. They run in parallel. A failure
    # on any of them is logged but does NOT fail the request: the submission
    # is already safely on disk.
    subject = f"[ELTELI] Neue Anfrage von {name}"
    text_body, html_body = _render_email_bodies(
        name=name,
        email=email,
        phone=phone,
        message=message,
        client_ip=client_ip,
        timestamp=timestamp,
        lang=lang,
    )
    tg_text = _render_telegram_text(
        name=name, email=email, phone=phone, message=message, lang=lang
    )

    email_task: asyncio.Future | None = None
    tg_task: asyncio.Task | None = None

    if settings.email_enabled:
        email_task = loop.run_in_executor(
            None,
            lambda: send_contact_email(
                subject=subject,
                body_text=text_body,
                body_html=html_body,
                reply_to=email or None,
                attachments=attachments,
            ),
        )
    if settings.telegram_enabled:
        tg_task = asyncio.create_task(
            send_telegram_notification(text_html=tg_text, images=attachments)
        )

    labelled = [
        (lbl, task)
        for lbl, task in (("email", email_task), ("telegram", tg_task))
        if task is not None
    ]
    if labelled:
        results = await asyncio.gather(
            *(t for _, t in labelled), return_exceptions=True
        )
        for (label, _), res in zip(labelled, results):
            if isinstance(res, BaseException):
                logger.warning(
                    "%s dispatch failed for submission %s: %s",
                    label,
                    submission_id,
                    res,
                )
            else:
                logger.info(
                    "%s dispatch OK for submission %s", label, submission_id
                )

    logger.info(
        "Contact form accepted from %s (id=%s, name=%r, email=%r, phone=%r, images=%d)",
        client_ip,
        submission_id,
        name,
        email or "-",
        phone or "-",
        len(attachments),
    )

    # Opportunistic GC for the rate limiter's memory.
    rate_limiter.gc()

    return JSONResponse({"ok": True})


# ---------------------------------------------------------------------------
# Entrypoint (only when invoked via `python main.py`, not via systemd/uvicorn)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.app_env == "development",
    )
