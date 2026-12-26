# API для Mini App

API проверяет Telegram initData и выдаёт сессию для каталога, профиля и учебного прогресса. Используй `BOT_TOKEN` нового бота, отдельный `SESSION_SECRET` и HTTPS-адрес Mini App в `WEB_API_ALLOWED_ORIGINS`.

## Локальная работа

Из корня репозитория запусти `python -m web_api.run`. По умолчанию API слушает порт 8080. Задай `STATS_DIR` отдельной пустой директорией для ALMAZ-BOT. Проверь запуск по `/healthz`.

## Развёртывание

- **Бот и владелец состояния.** Запусти `python telegram_bot.py` с `BOT_SYNC_MODE=owner`, `STATS_DIR` на выделенном постоянном диске и новым `BOT_SYNC_TOKEN`. Внутренний API слушает на `BOT_SYNC_PORT` (8081 по умолчанию). Владелец записывает профиль, прогресс и платежи.
- **Публичный шлюз.** Запусти `python -m web_api.run` с `BOT_SYNC_MODE=gateway`, тем же `BOT_SYNC_TOKEN` и приватным адресом владельца в `BOT_SYNC_URL`. Обоим сервисам нужны одинаковые `BOT_TOKEN` и `SESSION_SECRET`.
- **Mini App.** Собери приложение с публичным адресом API в `VITE_API_BASE_URL` и укажи адрес сборки в `MINIAPP_URL` у бота. `MINIAPP_ACCESS_MODE=admin_only` открывает вход админам и тестировщикам, `public` открывает его пользователям Telegram.

Для проверки из корня выполни `python -m pytest web_api/tests`. Тесты используют временное хранилище и синтетических пользователей.
