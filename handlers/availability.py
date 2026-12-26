"""Telegram empty states for sections that require a catalog or a data bank."""

async def unavailable_section(handler, callback, data):
    import telegram_bot as tb
    from services.badge_orders import sales_configured
    from services.histology_exam import test_catalog

    action = callback.data or ""
    unavailable = {
        "menu_tickets": not tb.VISIBLE_TICKETS,
        "random_ticket": not tb.VISIBLE_TICKETS,
        "menu_questions": not tb.QUESTIONS,
        "question_random": not tb.QUESTIONS,
        "question_by_number": not tb.QUESTIONS,
        "question_search": not tb.QUESTIONS,
        "quiz_start": not tb.QUESTIONS,
        "download_biology_tickets": not tb.VISIBLE_TICKETS,
        "chemistry_theory": not tb.CHEMISTRY_THEORY,
        "chemistry_tasks": not tb.CHEMISTRY_TASKS,
        "chemistry_labs": not tb.CHEMISTRY_LABS["labs"],
        "download_chemistry_labs": not tb.CHEMISTRY_LABS["labs"],
        "download_chemistry_tasks": not tb.CHEMISTRY_TASKS,
        "chem_theory_tickets": not tb.CHEMISTRY_THEORY_TICKETS,
        "chem_practice_tickets": not tb.CHEMISTRY_PRACTICE_TICKETS,
        "physics_test": not tb.PHYSICS_QUESTIONS,
        "physics_grade45": not tb.PHYSICS_GRADE45_QUESTIONS,
        "physics_extra": not tb.PHYSICS_EXTRA_QUESTIONS,
        "physics_tasks": not tb.PHYSICS_TASKS,
        "physics_test_tickets": not tb.PHYSICS_TEST_TICKETS,
        "physics_task_tickets": not tb.PHYSICS_TASK_TICKETS,
        "physics_theory_tickets": not tb.PHYSICS_THEORY_TICKETS,
        "download_physics_full": not tb.PHYSICS_QUESTIONS,
        "download_physics_grade45": not tb.PHYSICS_GRADE45_QUESTIONS,
        "download_physics_ticket_tasks": not tb.PHYSICS_TASK_TICKETS,
        "download_physics_tasks_cheatsheet": not tb.PHYSICS_TASKS,
        "anatomy_menu": not tb.ANATOMY,
        "anatomy_exam_test_start": not tb.ANATOMY_EXAM_TEST_PARTS,
        "histology_diagnostics": not tb.HISTOLOGY,
        "histology_guess_menu": not tb.HISTOLOGY,
        "oh:volumes": not tb.OPERATIVE_SURGERY["volumes"],
        "oh:instruments": not tb.OPERATIVE_SURGERY["instrument_groups"],
        "oh:projections": not tb.OPERATIVE_SURGERY["projections"],
        "oh:stations": not tb.OPERATIVE_SURGERY["practical_stations"],
        "phys:continue": not tb.PHYSIOLOGY["topics"],
        "phys:rk_menu": not tb.PHYSIOLOGY["boundary_controls"],
    }
    if unavailable.get(action):
        return await callback.answer("Материалы раздела пока не добавлены.", show_alert=True)
    if action.startswith("histology_test_start") and not test_catalog():
        return await callback.answer("Тесты пока не добавлены.", show_alert=True)
    if action.startswith(("subscription_", "sub_tier:", "sub_subject:", "buy_sub_", "sub_discount:")) and not tb.ACTIVE_SUBSCRIPTION_TIERS:
        return await callback.answer("Тарифы пока не добавлены.", show_alert=True)
    if action.startswith(("referral_battle", "rollcall_", "rc_")) and not (
        tb.is_battle_active() if action == "referral_battle" else tb.rollcall_contest_configured()
    ):
        return await callback.answer("Событие пока не объявлено.", show_alert=True)
    if action.startswith("badges:") and not sales_configured():
        return await callback.answer("Заказ бейджиков пока недоступен.", show_alert=True)
    if action.startswith(("admin_announce_anatomy_campaign", "admin_announce_winter_session",
                          "admin_announce_subscription")) and not tb.ACTIVE_SUBSCRIPTION_TIERS:
        return await callback.answer("Тарифы и анонсы пока не добавлены.", show_alert=True)
    if action.startswith("donate_rubles") and not tb.HELPER_ACCOUNT_URL:
        return await callback.answer("Контакт для перевода пока не настроен.", show_alert=True)
    return await handler(callback, data)
