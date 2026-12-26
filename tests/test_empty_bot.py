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
        assert user["id"] in tb.stats["total_users"]


if __name__ == "__main__":
    asyncio.run(check())
