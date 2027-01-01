# -*- coding: utf-8 -*-
"""Реферальная система, платная подписка и гейты доступа к предметам/разделам.

Чистая предикатная/учётная логика (кто и на каком основании имеет доступ), без UI/текстов/
клавиатур и без aiogram-хендлеров — те остаются в telegram_bot.py и обращаются сюда через
плоский реэкспорт (см. блок рядом с исходным местом каждой секции в telegram_bot.py).
"""
import json
import time
from pathlib import Path
from datetime import datetime

import telegram_bot as tb
from deployment import BOT_USERNAME, telegram_url
from services.miniapp_policy import public_launch


def _msk_deadline(year: int, month: int, day: int) -> float:
    """Полночь по МСК (tb.APP_TIMEZONE) указанной календарной даты, как unix-timestamp — а не
    time.mktime(date(...).timetuple()), который интерпретирует дату в часовом поясе КОНТЕЙНЕРА
    (Railway по умолчанию UTC). Меняет момент срабатывания константы-дедлайна для БУДУЩИХ выдач
    подписки на ~3 часа, но НИКОГДА не переписывает уже сохранённый sub["expires"] у существующих
    подписок — grant_subscription() лишь читает текущее значение константы в момент выдачи."""
    return datetime(year, month, day, tzinfo=tb.APP_TIMEZONE).timestamp()


def is_admin(user_id: int) -> bool:
    return user_id in tb.ADMIN_IDS

def is_assistant_admin(user_id: int) -> bool:
    return user_id in tb.stats["assistant_admins"]

def is_admin_or_assistant(user_id: int) -> bool:
    """Полный админ ИЛИ помощник администратора — используется только в гейтах доступа к
    контенту (Анатомия/Гистология/гейтящиеся предметы), НЕ в гейтах самой админ-панели.
    Помощник получает доступ ко всем разделам, но не получает права полного админа
    (выдача/отзыв доступа, рассылки, подписки и т.д. — только через отдельную,
    ограниченную панель помощника, см. секцию «ПОМОЩНИК АДМИНИСТРАТОРА»)."""
    return is_admin(user_id) or is_assistant_admin(user_id)

def is_payment_admin(user_id: int) -> bool:
    """Третья, отдельная от помощника роль — «админ платежей»: подтверждает рублёвые one-tap
    заявки (см. notify_admins_of_payment_request/cb_admin_confirm_sub в telegram_bot.py) и
    рассылает анонсы (подраздел «Анонсы», cb_admin_announcements_menu). НЕ пересекается с
    is_assistant_admin — у помощника свой контракт (доступ к разделам контента + урезанная
    панель "статистика + модерируемое сообщение"), сознательно без прав на платежи/рассылки;
    расширять его вместо создания отдельной роли значило бы менять уже задокументированный
    контракт помощника. stats["payment_admins"] — такой же плоский список user_id, как
    stats["assistant_admins"]."""
    return user_id in tb.stats["payment_admins"]


# ==================== ВРЕМЕННЫЕ ПРОМО-ОКНА ДОСТУПА ДЛЯ РАЗДЕЛОВ ====================
def start_section_promo(section: str, duration_seconds: int) -> float:
    """Делает раздел (по ключу, например "histology") бесплатным для всех до истечения окна."""
    until = time.time() + duration_seconds
    tb.stats.setdefault("section_promos", {})[section] = until
    tb.save_stats()
    return until

def is_section_promo_active(section: str) -> bool:
    return time.time() < tb.stats.get("section_promos", {}).get(section, 0)


# ==================== РЕФЕРАЛЬНАЯ СИСТЕМА ====================
# Раньше: разовый порог, открывающий доступ НАВСЕГДА после первого достижения. Теперь — порог
# ЕЖЕМЕСЯЧНО ОБНОВЛЯЕМЫХ рефералов: чтобы доступ оставался открытым, каждый календарный месяц
# нужно приводить заново REFERRAL_FULL_ACCESS_THRESHOLD НОВЫХ друзей (см. get_referral_count_this_month
# ниже) — рефералы прошлых месяцев в счёт текущего месяца не идут, "банковать" их нельзя.
# get_referral_count() (лифтайм-счётчик, ниже) при этом никуда не делся — им по-прежнему считаются
# лидерборд, битва рефералов и мгновенное уведомление "тебя пригласили N человек всего", просто ОН
# больше не решает вопрос доступа к контенту — этим теперь занимается ТОЛЬКО помесячный счётчик.
REFERRAL_FULL_ACCESS_THRESHOLD = 2  # столько НОВЫХ рефералов нужно каждый месяц, чтобы открыть доступ
REFERRAL_WARNING_THRESHOLD = 3  # столько предупреждений даём, прежде чем закрыть доступ
REFERRAL_WARNING_COOLDOWN_SECONDS = 4 * 60 * 60  # не чаще одного предупреждения раз в 4 часа
TEMP_ACCESS_GRANT_SECONDS = 7 * 24 * 60 * 60  # длительность временного восстановления доступа
GLOBAL_PROMO_SECONDS = 24 * 60 * 60  # длительность полного открытия всех разделов всем (раздел "global")
GLOBAL_PROMO_12H_SECONDS = 12 * 60 * 60  # укороченная версия того же промо, на 12 часов

def get_referral_link(user_id: int) -> str:
    url = telegram_url(BOT_USERNAME)
    return f"{url}?start=ref_{user_id}" if url else ""

def get_referral_count(user_id: int) -> int:
    """Рефералы за ВСЁ ВРЕМЯ — для лидерборда/битвы рефералов/мгновенного уведомления о новом
    реферале. НЕ используется для гейта доступа к контенту — см. get_referral_count_this_month."""
    return len(tb.stats["referrals"].get(str(user_id), []))

def _current_referral_month_key() -> str:
    return tb.local_today().strftime("%Y-%m")

def get_referral_count_this_month(user_id: int) -> int:
    """Рефералы, приведённые ИМЕННО в текущем календарном месяце — то, что реально сравнивается с
    REFERRAL_FULL_ACCESS_THRESHOLD для доступа к контенту. Тот же паттерн месяц-ключ + бегущий
    счётчик, сбрасываемый при смене периода, что и у ai_used_monthly (telegram_bot.py) — см.
    _increment_referral_month_count ниже."""
    entry = tb.stats["referral_monthly"].get(str(user_id))
    if not entry or entry.get("month") != _current_referral_month_key():
        return 0
    return entry.get("count", 0)

def get_referral_free_access_user_count() -> int:
    """Сколько пользователей ПРЯМО СЕЙЧАС пользуются ботом благодаря рефералам — т.е. привели
    REFERRAL_FULL_ACCESS_THRESHOLD (2) новых друзей ИМЕННО В ЭТОМ календарном месяце (тот же
    помесячный счётчик, что и в has_free_access/has_subject_access — см. get_referral_count_this_month
    выше). Это НЕ то же самое, что "Меньше N рефералов" в cb_admin_stats — та метрика лифтайм-based
    и отвечает на другой вопрос ("у скольких пользователей когда-либо было меньше N рефералов
    суммарно"); эта — сколько сейчас реально открыто по этому конкретному пути (не по подписке/
    ручному гранту/промо), в текущем месяце."""
    month = _current_referral_month_key()
    return sum(
        1 for entry in tb.stats["referral_monthly"].values()
        if entry.get("month") == month and entry.get("count", 0) >= REFERRAL_FULL_ACCESS_THRESHOLD
    )

def _increment_referral_month_count(user_id: int) -> None:
    month = _current_referral_month_key()
    entry = tb.stats["referral_monthly"].get(str(user_id))
    if not entry or entry.get("month") != month:
        entry = {"month": month, "count": 0}
    entry["count"] += 1
    tb.stats["referral_monthly"][str(user_id)] = entry

def get_temp_access_expiry(user_id: int) -> float:
    return tb.stats["temporary_access"].get(str(user_id), 0)

def has_temp_access(user_id: int) -> bool:
    return time.time() < get_temp_access_expiry(user_id)

# ==================== ПЛАТНАЯ ПОДПИСКА ====================
# Тарифы 1-11 — старая линейка (историческая, "subscription_version" не хранился в записи, что
# читается как version=1 через .get("subscription_version", 1)). ВСЕ сняты с продажи
# ("retired": True) — их условия НЕ меняются задним числом, они просто больше не показываются в
# магазине. У уже купивших их людей (и у уже выданных вручную/подарочных подписок) доступ
# продолжает работать ровно как был обещан на момент покупки — ни срок, ни права не трогаются
# задним числом, никакой миграции записей stats["subscriptions"] на новые tier id не производится.
# Тарифы 20-28 — новая линейка (актуальный прайс-лист, "subscription_version": 2 на новых выдачах).
# Никогда не переиспользуй id 1-19 для нового смысла — старые записи хранят только числовой tier id,
# и часть кода живьём резолвит его через SUBSCRIPTION_TIERS, так что переиспользование id задним
# числом переинтерпретировало бы то, что реальный покупатель уже оплатил.
TIER1_HISTOLOGY_DEADLINE = _msk_deadline(2027, 1, 1)  # легаси: гистология по СТАРЫМ выдачам тарифа 1 — до конца 2026 года
JULY_END_2026 = _msk_deadline(2026, 8, 1)  # тариф «Месяц» — предпросмотр Гистологии до конца июля 2026
OCT_2026_CUTOFF = _msk_deadline(2026, 10, 1)  # тариф 239₽ — до 1 октября 2026
NOV_END_2026_CUTOFF = _msk_deadline(2026, 12, 1)  # тариф 389₽ — до конца ноября 2026
FEB_2027_CUTOFF = _msk_deadline(2027, 2, 1)  # тариф 749₽ — до февраля 2027
# «До конца второго курса» — точная дата учебного календаря не была уточнена, взята оценка
# (конец лета 2027). Поправь SECOND_YEAR_END_2027, если известна точная дата окончания 2 курса.
# Используется и старым тарифом 9, и новым тарифом 26 — дата единая для обоих, менять с осторожностью:
# сдвиг задним числом изменил бы срок уже выданных подписок тарифа 9.
SECOND_YEAR_END_2027 = _msk_deadline(2027, 9, 1)

# --- Новая линейка (тарифы 20-28) ---
NOV_1_2026_CUTOFF = _msk_deadline(2026, 11, 1)  # тариф 22 «Все пересдачи» — до конца октября 2026
JAN_1_2027_CUTOFF = _msk_deadline(2027, 1, 1)  # тариф 23 «До зачёта по химии» — до конца декабря 2026
MAR_1_2027_CUTOFF = _msk_deadline(2027, 3, 1)  # тариф 24 «Зимняя сессия» — до конца февраля 2027
FIRST_YEAR_END_2027 = _msk_deadline(2027, 8, 1)  # тариф 25 «Весь первый курс» — до летних экзаменов 2027

# Старым платным подпискам (subscription_version 1, т.е. поле отсутствует в записи) — небольшой
# фиксированный AI-бонус поверх обычного бесплатного дневного лимита, не завязанный ни на один
# сохранённый в их записи тариф/поле (см. get_ai_plan() в telegram_bot.py). Контентные права такой
# подписки (anatomy/histology/scope/...) этот бонус никак не трогает.
LEGACY_PAID_AI_MONTHLY_BONUS = 60

ANATOMY_TEST_TIER_ID = 31
ANATOMY_HISTOLOGY_TIER_ID = 32
WINTER_TIER_ID = 24
ACADEMY_TIER_ID = 28
ANATOMY_TEST_SUBJECT = "anatomy_tests"
BIOCHEMISTRY_CREDIT_TIER_IDS = frozenset({3, 4, 9, 10, 11, WINTER_TIER_ID, 26, 27, 28, 29, 30})
BIOCHEMISTRY_CREDIT_SUMMARY = "Биохимия к зачёту — вопросы по темам, ответы и схемы"
BIOCHEMISTRY_CREDIT_BENEFIT = (
    "Биохимия к зачёту — 65 вопросов по темам с развёрнутыми ответами по учебнику "
    "Березова и Коровкина и кафедральным материалам. К каждому вопросу есть схема, "
    "которую можно увеличить в мини-приложении. Раздел «Билеты» готовится."
)

with (Path(__file__).resolve().parents[1] / "catalog" / "subscriptions.json").open(encoding="utf-8") as file:
    SUBSCRIPTION_TIERS = {int(tier_id): plan for tier_id, plan in json.load(file).items()}
# Витрина/оплата/анонсы: только то, что реально продаётся (без retired и без admin_only).
ACTIVE_SUBSCRIPTION_TIERS = {
    t: cfg for t, cfg in SUBSCRIPTION_TIERS.items() if not cfg.get("retired") and not cfg.get("admin_only")
}
# Ручная выдача подписки админом (по username/ID) — единственное место, которому НУЖНЫ
# admin_only-тарифы (призы розыгрышей и т.п.) в дополнение к обычным активным; retired всё равно
# исключены — прошлые тарифы не переиспользуются даже вручную, см. правило в SUBSCRIPTION_TIERS
# выше про "никогда не переиспользовать id снятого с продажи тарифа".
ADMIN_GRANTABLE_TIERS = {t: cfg for t, cfg in SUBSCRIPTION_TIERS.items() if not cfg.get("retired")}

DISCOUNT_RATE = 0.10  # разовая скидка 10% для пользователей без рефералов, промо-рассылкой
SATURDAY_DISCOUNT_RATE = 0.25

def discount_price(price: int) -> int:
    return round(price * (1 - DISCOUNT_RATE))


def subscription_sale_until() -> float:
    """The anatomy campaign has one durable 24-hour checkout window."""
    return float(tb.stats.get('subscription_sale_until') or 0)


def subscription_sale_active() -> bool:
    return time.time() < subscription_sale_until()


def subscription_sale_rate() -> float:
    """Return the active campaign rate; older promotions keep their 10% default."""
    try:
        rate = float(tb.stats.get('subscription_sale_rate', DISCOUNT_RATE))
    except (TypeError, ValueError):
        rate = DISCOUNT_RATE
    return rate if 0 < rate < 1 else DISCOUNT_RATE


def sale_price(price: int) -> int:
    return round(price * (1 - subscription_sale_rate()))

def subscription_price(user_id: int | None, tier_id: int, method: str) -> int:
    price_key = "price_stars" if method == "stars" else "price_rub"
    price = SUBSCRIPTION_TIERS[tier_id][price_key]
    if subscription_sale_active() and tier_id in ACTIVE_SUBSCRIPTION_TIERS:
        price = sale_price(price)
    if user_id is not None and tier_id == WINTER_TIER_ID and has_active_subscription(user_id):
        sub = get_subscription(user_id)
        if sub.get("tier") == ANATOMY_TEST_TIER_ID and sub.get("method") == method:
            price -= min(max(sub.get("price", 0), 0), SUBSCRIPTION_TIERS[ANATOMY_TEST_TIER_ID][price_key])
    return price

def get_tier_price_line(cfg: dict) -> str:
    return f"<b>{cfg['price_stars']}⭐</b>"

def sorted_active_tiers() -> list[tuple[int, dict]]:
    """Тарифы в порядке показа (menu_number), а не в порядке ключей SUBSCRIPTION_TIERS —
    так самые выгодные для нас предложения можно выводить первыми, не трогая сами tier id."""
    now = time.time()
    on_sale = ((tier, cfg) for tier, cfg in ACTIVE_SUBSCRIPTION_TIERS.items()
               if cfg.get("expires_at") is None or cfg["expires_at"] > now)
    return sorted(on_sale, key=lambda kv: kv[1].get("menu_number", 999))

def cheapest_active_tier(predicate=lambda cfg: True) -> dict:
    """Самый дешёвый тариф из числа продающихся сейчас, подходящий под predicate — чтобы не
    хардкодить цены/тарифы в текстах отдельно от SUBSCRIPTION_TIERS (см. CLAUDE.md pitfalls)."""
    candidates = [cfg for _, cfg in sorted_active_tiers() if predicate(cfg)]
    return min(candidates, key=lambda c: c["price_rub"], default={})

def cheapest_gated3_tier() -> dict:
    """Самый дешёвый тариф, открывающий все три предмета Био/Физ/Хим (не тариф с выбором
    одного предмета)."""
    return cheapest_active_tier(lambda cfg: cfg.get("first_year_access", True)
                                and not cfg.get("subject_choice_required") and not cfg.get("fixed_subject"))

def cheapest_histology_tier() -> dict:
    return cheapest_active_tier(lambda cfg: cfg.get("histology_until_rule") is not None)

def cheapest_anatomy_tier() -> dict:
    return cheapest_active_tier(lambda cfg: cfg.get("anatomy"))

def cheapest_biology_download_tier() -> dict:
    return cheapest_active_tier(lambda cfg: cfg.get("biology_download"))

def get_subscription(user_id: int) -> dict:
    return tb.stats["subscriptions"].get(str(user_id))

def has_active_subscription(user_id: int) -> bool:
    sub = get_subscription(user_id)
    if not sub:
        return False
    expires = sub.get("expires")
    return expires is None or time.time() < expires

def subscription_grants_first_year_subject(sub: dict, subject: str) -> bool:
    return sub.get("first_year_access", True) and sub.get("restricted_subject") in (None, subject)


def has_subject_access(user_id: int, subject: str) -> bool:
    """Доступ к конкретному гейтящемуся предмету (biology/physics/chemistry) — в отличие от
    has_free_access() учитывает, что тариф «3 дня, 1 предмет» открывает только ОДИН предмет."""
    if (
        is_admin_or_assistant(user_id)
        or is_section_promo_active("global")
        or get_referral_count_this_month(user_id) >= REFERRAL_FULL_ACCESS_THRESHOLD
        or user_id in tb.stats["manual_access_granted"]
        or has_temp_access(user_id)
    ):
        return True
    sub = get_subscription(user_id)
    if not sub or not has_active_subscription(user_id):
        return False
    return subscription_grants_first_year_subject(sub, subject)

def _sub_has_histology(sub: dict) -> bool:
    if "histology_access" in sub:
        if not sub["histology_access"]:
            return False
        until = sub.get("histology_until")
        return until is None or time.time() < until
    # легаси-подписки, выданные до введения этого поля
    if sub.get("scope") == "all" or sub.get("early_histology", False):
        return True
    return sub.get("tier") == 1 and time.time() < TIER1_HISTOLOGY_DEADLINE

def _sub_has_anatomy(sub: dict) -> bool:
    if "anatomy" in sub:
        return bool(sub["anatomy"])
    return sub.get("scope") == "all"

def _sub_has_biology_download(sub: dict) -> bool:
    if "biology_download" in sub:
        return bool(sub["biology_download"])
    return sub.get("scope") == "all"

def has_subscription_scope_all(user_id: int) -> bool:
    """Легаси-предикат для старых подписок (scope="all"). Новый код использует
    has_subscription_anatomy_access()/biology_tickets_download_ok() напрямую."""
    sub = get_subscription(user_id)
    return bool(sub) and sub.get("scope") == "all" and has_active_subscription(user_id)

def has_subscription_histology_access(user_id: int) -> bool:
    sub = get_subscription(user_id)
    if not sub or not has_active_subscription(user_id):
        return False
    return _sub_has_histology(sub)

def has_subscription_anatomy_access(user_id: int) -> bool:
    sub = get_subscription(user_id)
    if not sub or not has_active_subscription(user_id):
        return False
    return _sub_has_anatomy(sub)


def has_subscription_anatomy_tests_access(user_id: int) -> bool:
    return has_subscription_anatomy_access(user_id) or (
        has_active_subscription(user_id) and get_subscription(user_id).get("restricted_subject") == ANATOMY_TEST_SUBJECT
    )

def biology_tickets_download_ok(user_id: int) -> bool:
    if is_admin_or_assistant(user_id):
        return True
    sub = get_subscription(user_id)
    if not sub or not has_active_subscription(user_id):
        return False
    return _sub_has_biology_download(sub)

def grant_subscription(user_id: int, tier: int, method: str, price: int, subject: str | None = None, *, persist: bool = True) -> None:
    cfg = SUBSCRIPTION_TIERS[tier]
    now = time.time()
    if cfg.get("expires_at") is not None:
        expires = cfg["expires_at"]
    elif cfg.get("duration_days") is not None:
        expires = now + cfg["duration_days"] * 86400
    else:
        expires = None

    rule = cfg.get("histology_until_rule")
    histology_access = rule is not None
    histology_until = None if rule in (None, "expiry") else rule

    tb.stats["subscriptions"][str(user_id)] = {
        "tier": tier,
        "restricted_subject": subject if cfg.get("subject_choice_required") else cfg.get("fixed_subject"),
        "first_year_access": cfg.get("first_year_access", True),
        "expires": expires,
        "histology_access": histology_access,
        "histology_until": histology_until,
        "anatomy": cfg.get("anatomy", False),
        "biology_download": cfg.get("biology_download", False),
        "cheat_sheets": cfg.get("cheat_sheets", False),
        # subscription_version у легаси-тарифов (1-11) в cfg отсутствует — .get(..., 1) даёт version 1,
        # ровно то же самое, что и старое поведение .get("subscription_version", 1) при чтении записи
        # без этого поля вообще. Явно писать его в запись безопасно и для старых tier id: их 100%
        # не продают заново, а если когда-то и продадут вручную — это и будет version 1, как раньше.
        "subscription_version": cfg.get("subscription_version", 1),
        "purchased_at": now,
        "method": method,
        "price": price,
    }
    # Append-only — в отличие от stats["subscriptions"] (одна запись на пользователя, апгрейд/
    # повторная покупка ЗАТИРАЕТ предыдущую), этот журнал не теряет более ранние покупки того же
    # человека. Заведён специально ради get_monthly_payment_stats() ниже: без него посчитать
    # "сколько тарифов X купили в августе" для пользователя, который в сентябре купил другой
    # тариф, было бы невозможно — его августовская покупка иначе просто исчезла бы из
    # stats["subscriptions"]. Пишет ВСЕ методы (включая "rubles_manual") для полноты как общий
    # аудит-лог выдач — фильтрация только на подтверждённые оплаты (stars/rubles) происходит уже
    # в get_monthly_payment_stats(), а не здесь.
    tb.stats.setdefault("subscription_purchase_log", []).append({
        "user_id": user_id, "tier": tier, "method": method, "price": price, "ts": now,
    })
    if persist:
        tb.save_stats()

def _month_key_msk(ts: float) -> str:
    return datetime.fromtimestamp(ts, tb.APP_TIMEZONE).strftime("%Y-%m")

def get_monthly_payment_stats() -> dict:
    """Статистика ПОДТВЕРЖДЁННЫХ оплат (method in stars/rubles — ручные/призовые выдачи
    "rubles_manual" сюда не считаются, тот же принцип, что у sub_revenue_rubles в cb_admin_stats)
    по календарным месяцам МСК. Возвращает {"YYYY-MM": {"rubles_total", "stars_total",
    "tier_counts": {tier_id: count}, "source": "log"|"snapshot"}, ...} в хронологическом порядке.

    Источник данных для месяца, за который в stats["subscription_purchase_log"] (append-only,
    ведётся с момента появления этой функции — см. grant_subscription() выше) уже есть хотя бы
    одна запись, — сам этот журнал: он не теряет более ранние покупки при апгрейде/повторной
    покупке. Для более ранних месяцев (до того, как журнал начал вестись) — оценка по текущему
    снимку stats["subscriptions"]: там хранится только ПОСЛЕДНЯЯ известная покупка каждого
    пользователя, так что если человек с тех пор купил другой тариф, более ранняя покупка того
    месяца потеряна и не может быть учтена — это ограничение модели данных ДО этой функции, а не
    баг подсчёта. Чтобы админ не спутал точные месяцы с приблизительными, у каждого месяца есть
    "source"."""
    months: dict = {}

    log_months_covered = set()
    for entry in tb.stats.get("subscription_purchase_log", []):
        if entry["method"] not in ("stars", "rubles"):
            continue
        mk = _month_key_msk(entry["ts"])
        log_months_covered.add(mk)
        bucket = months.setdefault(mk, {"rubles_total": 0, "stars_total": 0, "tier_counts": {}, "source": "log"})
        if entry["method"] == "rubles":
            bucket["rubles_total"] += entry["price"]
        else:
            bucket["stars_total"] += entry["price"]
        bucket["tier_counts"][entry["tier"]] = bucket["tier_counts"].get(entry["tier"], 0) + 1

    for sub in tb.stats["subscriptions"].values():
        method = sub.get("method")
        if method not in ("stars", "rubles"):
            continue
        purchased_at = sub.get("purchased_at")
        if not purchased_at:
            continue
        mk = _month_key_msk(purchased_at)
        if mk in log_months_covered:
            continue  # этот месяц уже точно посчитан по журналу — снимок тут не нужен
        bucket = months.setdefault(mk, {"rubles_total": 0, "stars_total": 0, "tier_counts": {}, "source": "snapshot"})
        if method == "rubles":
            bucket["rubles_total"] += sub["price"]
        else:
            bucket["stars_total"] += sub["price"]
        tier = sub["tier"]
        bucket["tier_counts"][tier] = bucket["tier_counts"].get(tier, 0) + 1

    return dict(sorted(months.items()))

def has_free_access(user_id: int) -> bool:
    return (
        is_admin_or_assistant(user_id)
        or is_section_promo_active("global")
        or get_referral_count_this_month(user_id) >= REFERRAL_FULL_ACCESS_THRESHOLD
        or user_id in tb.stats["manual_access_granted"]
        or has_temp_access(user_id)
        or (has_active_subscription(user_id)
            and (sub := get_subscription(user_id)).get("first_year_access", True)
            and sub.get("restricted_subject") != ANATOMY_TEST_SUBJECT)
    )

def get_exhausted_users() -> list:
    """ID пользователей, у которых счётчик предупреждений достиг порога и до сих пор нет доступа."""
    return [
        int(uid_str) for uid_str, entry in tb.stats["referral_warnings"].items()
        if entry.get("count", 0) >= REFERRAL_WARNING_THRESHOLD and not has_free_access(int(uid_str))
    ]

def get_below_threshold_users() -> list:
    """ID пользователей, у которых прямо сейчас нет бесплатного доступа к предметным разделам —
    меньше REFERRAL_FULL_ACCESS_THRESHOLD рефералов В ЭТОМ МЕСЯЦЕ и нет подписки/ручного
    доступа/временного доступа. Пересчитывается на лету от has_free_access(), поэтому автоматически
    актуализируется при смене месяца (пользователь, набравший норму в прошлом месяце и не
    приведший новых друзей, снова попадает в эту когорту)."""
    return [uid for uid in tb.stats["total_users"] if not has_free_access(uid)]


async def register_referral(referrer_id: int, referred_id: int) -> None:
    if referrer_id == referred_id:
        return
    if str(referred_id) in tb.stats["referred_by"]:
        return  # у этого пользователя уже есть реферер, повторно не засчитываем
    tb.stats["referred_by"][str(referred_id)] = referrer_id
    refs = tb.stats["referrals"].setdefault(str(referrer_id), [])
    if referred_id not in refs:
        refs.append(referred_id)
        _increment_referral_month_count(referrer_id)
        tb.save_stats()
        month_count = get_referral_count_this_month(referrer_id)
        month_line = (
            f"В этом месяце: <b>{month_count}</b> из {REFERRAL_FULL_ACCESS_THRESHOLD}, нужных для доступа.\n"
            if month_count < REFERRAL_FULL_ACCESS_THRESHOLD else
            "В этом месяце норма выполнена — доступ открыт до конца месяца! 🎉\n"
        )
        try:
            await tb.bot.send_message(
                referrer_id,
                "🎉 <b>По твоей ссылке в бота зашёл новый пользователь!</b>\n\n"
                f"{month_line}"
                f"Всего приглашено за всё время: <b>{len(refs)}</b>",
                parse_mode="HTML"
            )
        except Exception:
            tb.logger.exception("Не удалось уведомить реферера %s", referrer_id)
    else:
        tb.save_stats()


# Без нужного числа рефералов закрыты только 3 раздела — Биология, Физика, Химия.
# Всё остальное (админка, рефералы, битва, поддержка автора, анатомия) доступно всегда.
# Разбито по предметам (а не одним плоским множеством) — с тарифа «3 дня, один предмет»
# подписка может закрывать доступ только к одному конкретному предмету, и гейту нужно знать,
# какому именно предмету принадлежит каждый callback, а не просто «гейтится ли он вообще».
GATED_CALLBACKS_BIOLOGY = {
    "menu_biology", "menu_tickets", "menu_questions",
    "quiz_start", "quiz_show_answer", "quiz_know", "quiz_dont_know", "quiz_stop",
    "random_ticket", "question_random", "question_by_number", "question_search",
    # download_biology_tickets гейтится отдельно, biology_tickets_download_ok().
}
GATED_PREFIXES_BIOLOGY = ("ticket:", "ticket_q:", "qpage:", "q:")

GATED_CALLBACKS_PHYSICS = {
    "menu_physics", "physics_tickets", "physics_theory_tickets", "physics_test_tickets",
    "physics_task_tickets",
    "physics_test", "physics_tasks", "download_physics_full", "download_physics_ticket_tasks",
    "physics_grade45", "download_physics_grade45", "download_physics_tasks_cheatsheet", "physics_extra",
}
GATED_PREFIXES_PHYSICS = (
    "phys_test_ticket:", "phys_test_ticket_tasks:", "phys_test_ticket_task_show:", "physics_page:", "physics_q:",
    "phystask_topic:", "phystask_formulas:", "phystask_list:", "phystask_show:", "physics45_q:",
    "phys_theory_ticket:", "phys_theory_q:", "physics_extra_q:",
    "phys_task_ticket:", "phys_task_ticket_show:",
)

GATED_CALLBACKS_CHEMISTRY = {
    "menu_chemistry", "chemistry_theory", "chemistry_theory_list",
    "chemistry_tasks", "chemistry_labs", "download_chemistry_labs", "download_chemistry_tasks",
    "chemistry_tickets", "chem_theory_tickets", "chem_practice_tickets", "chemtest",
}
GATED_PREFIXES_CHEMISTRY = (
    "chem_theory:", "chemtask_topic:", "chemtask_formulas:", "chemtask_list:", "chemtask_show:",
    "lab:", "lab_exp:", "lab_calc:", "lab_summary:", "lab_review:",
    "chem_theory_ticket:", "chem_theory_q:", "chem_practice_ticket:", "chemtest:", "chemtask_media:",
)

PUBLIC_CHEMISTRY_CALLBACKS = {"menu_chemistry", "chemistry_tasks", "download_chemistry_tasks", "chemtest"}
PUBLIC_CHEMISTRY_PREFIXES = (
    "chemtask_topic:", "chemtask_formulas:", "chemtask_list:", "chemtask_show:", "chemtask_media:", "chemtest:",
)

GATED_CALLBACKS = GATED_CALLBACKS_BIOLOGY | GATED_CALLBACKS_PHYSICS | GATED_CALLBACKS_CHEMISTRY
GATED_PREFIXES = GATED_PREFIXES_BIOLOGY + GATED_PREFIXES_PHYSICS + GATED_PREFIXES_CHEMISTRY

def get_gated_subject(data: str) -> str | None:
    """Возвращает 'biology'/'physics'/'chemistry', если callback относится к одному из закрытых
    разделов, иначе None (раздел не гейтится вообще)."""
    if public_launch() and (data in PUBLIC_CHEMISTRY_CALLBACKS or data.startswith(PUBLIC_CHEMISTRY_PREFIXES)):
        return None
    if data in GATED_CALLBACKS_BIOLOGY or data.startswith(GATED_PREFIXES_BIOLOGY):
        return "biology"
    if data in GATED_CALLBACKS_PHYSICS or data.startswith(GATED_PREFIXES_PHYSICS):
        return "physics"
    if data in GATED_CALLBACKS_CHEMISTRY or data.startswith(GATED_PREFIXES_CHEMISTRY):
        return "chemistry"
    return None

def is_gated_callback(data: str) -> bool:
    return get_gated_subject(data) is not None


def chemistry_tickets_access_ok(user_id: int) -> bool:
    """Дополнительное, более строгое ограничение только для раздела «Билеты» химии — обычного
    гейта по предмету (референт REFERRAL_FULL_ACCESS_THRESHOLD рефералов ИЛИ любой доступ к
    Химии, включая ручной/временный доступ и промо) недостаточно. Сюда пускают только по
    REFERRAL_FULL_ACCESS_THRESHOLD рефералам либо по активной подписке ценой от 89₽ — то есть
    ручной/временный доступ и промо-акции ("Снять все ограничения") здесь не считаются. Порог
    89₽ — историческая цена самого дешёвого тарифа, открывавшего все три гейтящихся предмета
    разом (не привязан к текущему каталогу тарифов) — новый тариф 20 (99₽) уже проходит его
    без изменений. Дополнительно уважает restricted_subject: тариф с выбором ОДНОГО предмета
    (например 20 или легаси 5) открывает билеты по химии, только если выбрана именно химия —
    без этой проверки подписка на Биологию/Физику той же ценовой категории ошибочно тоже
    открывала бы билеты по химии (пред-существовавший пробел, здесь же и закрытый)."""
    if not ACTIVE_SUBSCRIPTION_TIERS or is_admin_or_assistant(user_id):
        return True
    if get_referral_count_this_month(user_id) >= REFERRAL_FULL_ACCESS_THRESHOLD:
        return True
    sub = get_subscription(user_id)
    if sub and has_active_subscription(user_id):
        cfg = SUBSCRIPTION_TIERS.get(sub.get("tier"), {})
        if cfg.get("price_rub", 0) >= 89 and subscription_grants_first_year_subject(sub, "chemistry"):
            return True
    return False
