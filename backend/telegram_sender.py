"""Telegram Bot API delivery — text message plus optional images.

Uses httpx for async HTTP. Only the small subset of the Bot API we need.
Docs: https://core.telegram.org/bots/api
"""

from __future__ import annotations

import logging
from typing import Iterable

import httpx

from config import settings

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org"


def _api_url(method: str) -> str:
    return f"{TELEGRAM_API_BASE}/bot{settings.telegram_bot_token}/{method}"


async def send_telegram_notification(
    text_html: str,
    images: Iterable[tuple[str, bytes, str]] = (),
) -> None:
    """Send a formatted text message and optionally a media group of images.

    Parameters
    ----------
    text_html : str
        HTML-formatted message body (see Telegram HTML parse mode rules).
    images : Iterable[(filename, content_bytes, mime_type)]
        Images to send as a media group with the text as caption on the first.

    Raises
    ------
    RuntimeError
        If Telegram is not configured.
    httpx.HTTPError
        If the API call fails.
    """
    if not settings.telegram_enabled:
        raise RuntimeError("Telegram is not configured — check TELEGRAM_* env vars")

    images_list = list(images)

    async with httpx.AsyncClient(timeout=30.0) as client:
        if not images_list:
            # Simple text message.
            resp = await client.post(
                _api_url("sendMessage"),
                json={
                    "chat_id": settings.telegram_chat_id,
                    "text": text_html,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": True,
                },
            )
            resp.raise_for_status()
            logger.info("Telegram text message sent")
            return

        # Media group: up to 10 items. First item carries the caption.
        # We build multipart with attach:// references.
        files: dict[str, tuple[str, bytes, str]] = {}
        media = []
        for idx, (filename, content, mime_type) in enumerate(images_list[:10]):
            key = f"photo{idx}"
            files[key] = (filename, content, mime_type or "image/jpeg")
            item: dict = {"type": "photo", "media": f"attach://{key}"}
            if idx == 0:
                item["caption"] = text_html
                item["parse_mode"] = "HTML"
            media.append(item)

        # sendMediaGroup expects media as JSON string field + file parts.
        import json

        data = {
            "chat_id": settings.telegram_chat_id,
            "media": json.dumps(media),
        }
        resp = await client.post(_api_url("sendMediaGroup"), data=data, files=files)
        resp.raise_for_status()
        logger.info(
            "Telegram media group sent (%d images, caption len=%d)",
            len(images_list),
            len(text_html),
        )
