"""Telegram settings for this deployment."""
import os
import re


def username(variable: str) -> str:
    value = os.getenv(variable, "").strip().removeprefix("@")
    if value and not re.fullmatch(r"[A-Za-z0-9_]{5,32}", value):
        raise ValueError(f"{variable} must be a Telegram username")
    return value


def telegram_url(handle: str) -> str:
    return f"https://t.me/{handle.lstrip('@')}" if handle else ""


ADMIN_IDS = {int(value) for item in os.getenv("ADMIN_IDS", "").split(",") if (value := item.strip())}
BOT_USERNAME = username("BOT_USERNAME")
SUPPORT_USERNAME = username("SUPPORT_USERNAME")
SUPPORT_URL = telegram_url(SUPPORT_USERNAME)
_channel = username("CHANNEL_USERNAME")
CHANNEL_ID = f"@{_channel}" if _channel else ""
