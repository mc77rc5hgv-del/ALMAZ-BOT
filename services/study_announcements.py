"""Audience-facing copy and shortcuts for the second-year announcement templates."""

from pathlib import Path

from deployment import BOT_USERNAME, telegram_url

from aiogram.types import WebAppInfo
from aiogram.utils.keyboard import InlineKeyboardBuilder

from services.access import (
    ACADEMY_TIER_ID,
    ANATOMY_HISTOLOGY_TIER_ID,
    ANATOMY_TEST_TIER_ID,
    SUBSCRIPTION_TIERS,
    WINTER_TIER_ID,
    discount_price,
)
from services.content_access import EXAM_TRIAL_HOURS


ANATOMY_CAMPAIGN_IMAGE = Path(__file__).resolve().parents[1] / 'images' / 'announcements' / 'anatomy-exam-tests.png'
WINTER_SESSION_IMAGE = Path(__file__).resolve().parents[1] / 'images' / 'announcements' / 'winter-session-exam.jpg'
WINTER_SESSION_SALE_RATE = 0.10
OFFER_TIER_IDS = (ANATOMY_TEST_TIER_ID, ANATOMY_HISTOLOGY_TIER_ID, WINTER_TIER_ID, 26)
QUICK_ACTIONS = {
    **{key: f'announce_offer:{tier_id}'
       for key, tier_id in zip(('тесты', 'комплект', 'сессия', 'весь-курс'), OFFER_TIER_IDS, strict=True)},
    'пробный': 'study_trial:histology',
    'пример-анатомия': 'study_sample:anatomy_tests:0',
    'пример-гистология': 'study_sample:histology:0',
    'тесты-анатомия': 'anatomy_exam_test_menu',
    'тесты-гистология': 'histology_tests',
}


def winter_session_text():
    return "📚 <b>Подготовка к сессии</b>\n\nУчебные разделы доступны в боте и Mini App."


def winter_session_keyboard(miniapp_url: str | None = None):
    builder = InlineKeyboardBuilder()
    for tier_id in (*OFFER_TIER_IDS, ACADEMY_TIER_ID):
        if plan := SUBSCRIPTION_TIERS.get(tier_id):
            builder.button(text=plan["title"], callback_data=f"announce_offer:{tier_id}")
    if BOT_USERNAME:
        builder.button(text='🤖 Открыть бота', url=telegram_url(BOT_USERNAME), style='primary')
    if miniapp_url:
        builder.button(text='📱 Открыть Mini App', web_app=WebAppInfo(url=miniapp_url), style='success')
    return builder.adjust(1).as_markup()


def anatomy_test_campaign_text():
    return "🦴 <b>Тесты по анатомии</b>\n\nОткрой экзаменационный раздел в боте."


def anatomy_test_campaign_keyboard():
    builder = InlineKeyboardBuilder()
    labels = (
        ('🦴 Тесты по анатомии', 'тесты', None),
        ('🔬 Анатомия + гистология', 'комплект', 'success'),
        ('📚 Зимняя сессия', 'сессия', None),
        ('👑 ЛУЧШИЙ ВЫБОР · до конца 2 курса', 'весь-курс', 'primary'),
    )
    for (label, action, style), tier_id in zip(labels, OFFER_TIER_IDS, strict=True):
        if tier_id not in SUBSCRIPTION_TIERS:
            continue
        price = SUBSCRIPTION_TIERS[tier_id]['price_rub']
        builder.button(text=f'{label} · {price}→{discount_price(price)} ₽',
                       callback_data=QUICK_ACTIONS[action], style=style)
    builder.button(text='👥 Пригласить двух друзей', callback_data='referral_info')
    return builder.adjust(1).as_markup()


def subscription_text():
    plans = "\n".join(
        f"{cfg['title']} · {cfg['price_stars']} ⭐" for cfg in SUBSCRIPTION_TIERS.values()
        if not (cfg.get("retired") or cfg.get("admin_only"))
    )
    return "💎 <b>Подписки ALMAZ</b>\n\n" + (plans or "Тарифы пока не добавлены.")


def subscription_keyboard():
    builder = InlineKeyboardBuilder()
    for tier_id, plan in SUBSCRIPTION_TIERS.items():
        if not plan.get("retired") and not plan.get("admin_only"):
            builder.button(text=f"{plan['title']} · {plan['price_stars']} ⭐", callback_data=f"announce_offer:{tier_id}")
    return builder.adjust(1).as_markup()


def trial_text():
    return (
        f'🎁 <b>Анатомия и гистология бесплатно на {EXAM_TRIAL_HOURS} часов</b>\n'
        '<i>Загляни внутрь и попробуй задания в своём темпе.</i>\n\n'
        '🦴 <b>Анатомия</b> — экзаменационные тесты, билеты, теория и практика.\n'
        '🔬 <b>Гистология</b> — тесты, теория, диагностики 1–5 и «Угадай препарат».\n\n'
        'Три вопроса по анатомии и один микропрепарат доступны сразу. '
        f'Общий таймер для бота и Mini App включится по кнопке <b>«Начать бесплатные {EXAM_TRIAL_HOURS} часов»</b>.\n\n'
        '<i>Пробный доступ выдаётся один раз. Для запуска не нужны оплата и приглашения.</i>'
    )


def trial_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text=f'🎁 Начать бесплатные {EXAM_TRIAL_HOURS} часов',
                   callback_data=QUICK_ACTIONS['пробный'], style='success')
    builder.button(text='🦴 3 пробных вопроса', callback_data=QUICK_ACTIONS['пример-анатомия'])
    builder.button(text='🔬 Угадай препарат · пример', callback_data=QUICK_ACTIONS['пример-гистология'])
    return builder.adjust(1).as_markup()
