import asyncio
from unittest.mock import patch

from aiogram.types import Update

from _bootstrap import tb


async def check():
    user = {"id": 12930451, "first_name": "Тест", "is_bot": False}
    message = {"message_id": 1, "date": 1700000000, "chat": {"id": user["id"], "type": "private"}, "from": user}
    requests = []

    async def record(_, bot, method, timeout=None):
        requests.append(method)
        return True

    with patch.object(type(tb.bot.session), "__call__", record):
        await tb.dp.feed_update(tb.bot, Update.model_validate({
            "update_id": 1, "message": {**message, "text": "/start"},
        }))
        assert any(getattr(request, "reply_markup", None) for request in requests)

        actions = (
            "course_menu:1", "course_menu:2", "menu_biology", "menu_physics", "menu_chemistry",
            "anatomy_root", "histology_menu", "oh:menu", "phys:menu", "dyn_c:1",
            "subscription_menu", "badges:menu", "random_ticket", "physics_test",
            "chemistry_labs", "anatomy_menu", "histology_test_start",
            "chemistry_tasks", "chemtask_topic:1", "chemtask_formulas:1",
            "chemtask_list:1", "chemtask_show:1:9", "chemtask_media:1:9",
            "chemtest", "chemtest:g:1-21", "chemtest:g:thermodynamics-kinetics", "chemtest:q:1-1",
        )
        for i, action in enumerate(actions, 2):
            requests.clear()
            await tb.dp.feed_update(tb.bot, Update.model_validate({
                "update_id": i,
                "callback_query": {
                    "id": str(i), "from": user, "chat_instance": "chat",
                    "message": message, "data": action,
                },
            }))
            assert requests, action
            if action == "chemistry_tasks":
                markup = next(request.reply_markup for request in requests if getattr(request, "reply_markup", None))
                buttons = [button for row in markup.inline_keyboard for button in row]
                assert sum(button.callback_data.startswith("chemtask_topic:") for button in buttons) == 8
            if action == "chemtask_show:1:9":
                text = next(request.text for request in requests if getattr(request, "text", None))
                assert all(f"<b>{label}</b>" in text for label in ("Условие", "Алгоритм", "Решение", "Ответ", "Проверка результата"))
                assert "807,60 °C" in text
                assert "https://openstax.org/books/chemistry-2e/pages/16-4-free-energy" in text
            if action == "chemtask_media:1:9":
                assert any(getattr(request, "photo", None) for request in requests)
            if action == "chemtest":
                markup = next(request.reply_markup for request in requests if getattr(request, "reply_markup", None))
                buttons = [button for row in markup.inline_keyboard for button in row]
                assert sum(button.callback_data.startswith("chemtest:g:") for button in buttons) == 7
            if action == "chemtest:g:1-21":
                assert any("минимума производства энтропии" in (getattr(request, "text", "") or "") for request in requests)
            if action == "chemtest:g:thermodynamics-kinetics":
                assert any("Термодинамическая система" in (getattr(request, "text", "") or "") for request in requests)
                assert not any(getattr(request, "photo", None) for request in requests)
        assert user["id"] in tb.stats["total_users"]

        requests.clear()
        await tb.dp.feed_update(tb.bot, Update.model_validate({
            "update_id": 100,
            "callback_query": {
                "id": "100", "from": user, "chat_instance": "chat",
                "message": message, "data": "chemtest:a:1-1:0",
            },
        }))
        keyboard = next(request.reply_markup for request in requests if getattr(request, "reply_markup", None))
        buttons = {button.text: button.style for row in keyboard.inline_keyboard for button in row}
        assert buttons["✕ A"] == "danger"
        assert buttons["✓ E"] == "success"

        for update_id, action in ((101, "chemtest:q:1-19"), (102, "chemtest:a:1-19:2")):
            requests.clear()
            await tb.dp.feed_update(tb.bot, Update.model_validate({
                "update_id": update_id,
                "callback_query": {
                    "id": str(update_id), "from": user, "chat_instance": "chat",
                    "message": message, "data": action,
                },
            }))
        keyboard = next(request.reply_markup for request in requests if getattr(request, "reply_markup", None))
        buttons = {button.text: button.style for row in keyboard.inline_keyboard for button in row}
        assert buttons["✓ C"] == "success"


if __name__ == "__main__":
    asyncio.run(check())
