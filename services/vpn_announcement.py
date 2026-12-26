"""MED VPN announcement for the admin broadcast editor."""

import os
from pathlib import Path

from aiogram.utils.keyboard import InlineKeyboardBuilder

IMAGE = Path(__file__).resolve().parents[1] / "images" / "announcements" / "med-vpn-referrals.jpg"
PLANS_URL = os.getenv("PARTNER_URL", "").strip()


def text():
    return "<b>Партнёрский сервис</b>"



def keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="Пользоваться VPN", url=PLANS_URL, style="primary")
    builder.button(text="Заработать на VPN", url=PLANS_URL, style="success")
    return builder.adjust(1).as_markup()
