"""Раздел «Химия» (теория с навигацией, билеты, задачи, лабораторные работы, главное меню
предмета, скачивание файлов) — Router вместо прямой регистрации на глобальном dp (Phase 3
рефакторинга, см. CLAUDE.md — та же схема, что у Гистологии/Анатомии/Биологии/Физики). Импортирует
telegram_bot как tb — циклическая связь разрешается тем, что этот импорт стоит там же, где раньше
стояла эта секция.

Все хендлеры здесь — callback_query с уникальными фильтрами, безопасно для порядка dp (здесь нет
ни одного @dp.message). Клавиатурные билдеры, `chemistry_tickets_access_ok` (секция "ХИМИЯ" в
начале telegram_bot.py) и файловые билдеры (build_chemistry_labs_file и т.д., секция "ВЫГРУЗКА
РАЗДЕЛОВ В WORD-ФАЙЛ") НЕ перенесены — используются в основном другими, неперемещёнными частями
файла, так что их разумнее оставить на месте и обращаться к ним как tb.*."""
import os
from dataclasses import dataclass, field
from html import escape

from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, InlineKeyboardButton, InputMediaPhoto, LinkPreviewOptions, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import telegram_bot as tb
from services import chemistry_tasks, chemistry_tests
from services.telegram_ui import safe_delete_message

router = Router()

CHEMISTRY_LAB_REVIEWS_DIR = os.path.join(tb.IMAGES_DIR, "chemistry", "lab_reviews")


@dataclass
class ChemistryTestAttempt:
    group_id: str
    current: str
    answers: dict[str, int] = field(default_factory=dict)

    def correct_count(self) -> int:
        return sum(
            selected in chemistry_tests.QUESTIONS[question_id][2]["correct_indices"]
            for question_id, selected in self.answers.items()
        )


chemistry_test_attempts: dict[int, ChemistryTestAttempt] = {}


@router.callback_query(F.data == "chemtest")
async def cb_chemistry_tests(callback: CallbackQuery):
    await callback.answer()
    builder = InlineKeyboardBuilder()
    for group in chemistry_tests.GROUPS:
        builder.button(text=f"{group['title']} · {len(group['questions'])}", callback_data=f"chemtest:g:{group['id']}")
    builder.button(text="‹ Химия", callback_data="menu_chemistry")
    await tb.safe_edit_text(callback.message, "🧪 Тесты по химии · 2025/2026\n\nВыбери тему.",
                            reply_markup=builder.adjust(1).as_markup())


@router.callback_query(F.data.startswith("chemtest:g:"))
async def cb_chemistry_tests_group(callback: CallbackQuery):
    entry = chemistry_tests.resolve_group(callback.data.split(":")[-1])
    if not entry or not isinstance(callback.message, Message):
        await callback.answer("Тема не найдена.", show_alert=True)
        return
    group, start_index = entry
    question = group["questions"][start_index]
    attempt = ChemistryTestAttempt(group["id"], question["id"])
    chemistry_test_attempts[callback.from_user.id] = attempt
    await callback.answer()
    await render_chemistry_test_question(callback.message, attempt)


def chemistry_test_keyboard(group, index, question, selected):
    builder = InlineKeyboardBuilder()
    correct = question["correct_indices"]
    for option, label in enumerate(question["labels"] if correct else []):
        style = None
        if selected is not None:
            if option in correct:
                label, style = "✓ " + label, "success"
            elif option == selected:
                label, style = "✕ " + label, "danger"
        action = "chemtest:done" if selected is not None else f"chemtest:a:{question['id']}:{option}"
        builder.button(text=label, callback_data=action, style=style)
    builder.adjust(4)
    questions = group["questions"]
    navigation = []
    if index:
        navigation.append(InlineKeyboardButton(text="‹ Назад", callback_data=f"chemtest:q:{questions[index - 1]['id']}"))
    if selected is not None or not correct:
        if index + 1 < len(questions):
            navigation.append(InlineKeyboardButton(text="Следующий вопрос ›", callback_data=f"chemtest:q:{questions[index + 1]['id']}"))
        else:
            navigation.append(InlineKeyboardButton(text="Показать результат", callback_data=f"chemtest:r:{group['id']}"))
    if navigation:
        builder.row(*navigation)
    builder.row(InlineKeyboardButton(text="К списку тестов", callback_data="chemtest"))
    return builder.as_markup()


async def render_chemistry_test_question(message: Message, attempt: ChemistryTestAttempt, *, answered=False):
    group, index, question = chemistry_tests.QUESTIONS[attempt.current]
    selected = attempt.answers.get(attempt.current)
    correct = question["correct_indices"]
    right = attempt.correct_count()
    total = len(group["questions"])
    lines = [
        f"🧪 <b>{escape(group['title'])}</b>",
        f"Вопрос <b>{index + 1} из {total}</b> · ✅ {right} · ❌ {len(attempt.answers) - right}",
        "",
        f"<b>№ {escape(question['number'])}. {escape(question['question'])}</b>",
        "",
    ]
    for i, (label, option) in enumerate(zip(question["labels"], question["options"], strict=True)):
        mark = ""
        if selected is not None:
            mark = " ✅" if i in correct else " ❌" if i == selected else ""
        lines.append(f"<b>{escape(label)})</b> {escape(option)}{mark}")
    if selected is not None:
        lines.append("\n<b>Верно</b>" if selected in correct else "\n<b>Неверно</b>")
    elif not correct:
        lines.append("\nОтвет в источнике не отмечен.")
    text = "\n".join(lines)
    markup = chemistry_test_keyboard(group, index, question, selected)
    figure = question.get("figure")
    if not figure:
        await tb.safe_edit_text(message, text, parse_mode="HTML", reply_markup=markup)
        return
    image = FSInputFile(chemistry_tests.ROOT / figure)
    if message.photo and answered:
        await message.edit_caption(caption=text, parse_mode="HTML", reply_markup=markup)
    elif message.photo:
        await message.edit_media(InputMediaPhoto(media=image, caption=text, parse_mode="HTML"), reply_markup=markup)
    else:
        await message.answer_photo(image, caption=text, parse_mode="HTML", reply_markup=markup)
        await safe_delete_message(message)


@router.callback_query(F.data.regexp(r"^chemtest:q:[a-z0-9-]+$"))
async def cb_chemistry_test_question(callback: CallbackQuery):
    question_id = callback.data.split(":")[-1]
    entry = chemistry_tests.QUESTIONS.get(question_id)
    if not entry or not isinstance(callback.message, Message):
        await callback.answer("Вопрос не найден.", show_alert=True)
        return
    user_id = callback.from_user.id
    group = entry[0]
    attempt = chemistry_test_attempts.get(user_id)
    if attempt is None or attempt.group_id != group["id"]:
        attempt = ChemistryTestAttempt(group["id"], question_id)
        chemistry_test_attempts[user_id] = attempt
    attempt.current = question_id
    await callback.answer()
    await render_chemistry_test_question(callback.message, attempt)


@router.callback_query(F.data.regexp(r"^chemtest:a:[a-z0-9-]+:[0-7]$"))
async def cb_chemistry_test_answer(callback: CallbackQuery):
    _, _, question_id, selected_number = callback.data.split(":")
    entry = chemistry_tests.QUESTIONS.get(question_id)
    selected = int(selected_number)
    if (not entry or not entry[2]["correct_indices"] or selected >= len(entry[2]["labels"])
            or not isinstance(callback.message, Message)):
        await callback.answer("Вариант ответа не найден.", show_alert=True)
        return
    _, _, question = entry
    attempt = chemistry_test_attempts.get(callback.from_user.id)
    if attempt is None or attempt.current != question_id:
        await callback.answer("Открой текущий вопрос теста.", show_alert=True)
        return
    if question_id in attempt.answers:
        await callback.answer("Ответ уже зафиксирован.")
        return
    attempt.answers[question_id] = selected
    correct = question["correct_indices"]
    result = "✓ Верно" if selected in correct else "✕ Неверно"
    await callback.answer(result)
    await render_chemistry_test_question(callback.message, attempt, answered=True)


@router.callback_query(F.data.regexp(r"^chemtest:r:[a-z0-9-]+$"))
async def cb_chemistry_test_result(callback: CallbackQuery):
    group_id = callback.data.split(":")[-1]
    attempt = chemistry_test_attempts.get(callback.from_user.id)
    if attempt is None or attempt.group_id != group_id:
        await callback.answer("Начни тест заново.", show_alert=True)
        return
    await callback.answer()
    group = chemistry_tests.GROUP_BY_ID[group_id]
    right = attempt.correct_count()
    total = len(group["questions"])
    text = (
        f"<b>Результат теста</b>\n{escape(group['title'])}\n\n"
        f"✅ Верно: {right}\n❌ Ошибок: {len(attempt.answers) - right}\n"
        f"Без оценки: {total - len(attempt.answers)}"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="Пройти заново", callback_data=f"chemtest:g:{group_id}")
    builder.button(text="К списку тестов", callback_data="chemtest")
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=builder.adjust(1).as_markup())


@router.callback_query(F.data == "chemtest:done")
async def cb_chemistry_test_done(callback: CallbackQuery):
    await callback.answer()

# ==================== ХИМИЯ - ТЕОРИЯ (С НАВИГАЦИЕЙ) ====================
@router.callback_query(F.data == "chemistry_theory")
async def cb_chemistry_theory(callback: CallbackQuery):
    await callback.answer()
    await tb.safe_edit_text(
        callback.message,
        f"📚 <b>Теория по химии</b>\n{tb.DIVIDER}\n\nВыбери тему:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_theory_list()
    )

@router.callback_query(F.data.startswith("chem_theory:"))
async def cb_show_theory_topic(callback: CallbackQuery):
    await callback.answer()
    num = int(callback.data.split(":")[1])
    topic = tb.CHEMISTRY_THEORY.get(str(num))
    if not topic:
        await callback.answer("Тема не найдена", show_alert=True)
        return
    text = f"📖 <b>{topic['title']}</b>\n{tb.DIVIDER}\n\n{topic['content']}"
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=tb.get_theory_navigation(num))

@router.callback_query(F.data == "chemistry_theory_list")
async def cb_theory_list(callback: CallbackQuery):
    await callback.answer()
    await tb.safe_edit_text(
        callback.message,
        f"📚 <b>Теория по химии</b>\n{tb.DIVIDER}\n\nВыбери тему:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_theory_list()
    )

# ==================== ХИМИЯ - БИЛЕТЫ ====================
@router.callback_query(F.data == "chemistry_tickets")
async def cb_chemistry_tickets(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    await tb.safe_edit_text(
        callback.message,
        f"🎫 <b>Билеты по химии</b>\n{tb.DIVIDER}\n\nВыбери раздел:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_tickets_menu()
    )

@router.callback_query(F.data == "chem_theory_tickets")
async def cb_chem_theory_tickets(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    await tb.safe_edit_text(
        callback.message,
        f"📖 <b>Билеты теории</b>\n{tb.DIVIDER}\n\nВыбери билет:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_theory_tickets_keyboard()
    )

@router.callback_query(F.data.startswith("chem_theory_ticket:"))
async def cb_chem_theory_ticket(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    num = callback.data.split(":")[1]
    ticket = tb.CHEMISTRY_THEORY_TICKETS.get(num)
    if not ticket:
        await callback.answer("Билет не найден", show_alert=True)
        return
    await tb.safe_edit_text(
        callback.message,
        f"📖 <b>{ticket['title']}</b>\n{tb.DIVIDER}\n\nВыбери вопрос:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_theory_ticket_detail_keyboard(num)
    )

@router.callback_query(F.data.startswith("chem_theory_q:"))
async def cb_chem_theory_question(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    _, num, idx_s = callback.data.split(":")
    idx = int(idx_s)
    ticket = tb.CHEMISTRY_THEORY_TICKETS.get(num)
    if not ticket or idx >= len(ticket["questions"]):
        await callback.answer("Вопрос не найден", show_alert=True)
        return
    q = ticket["questions"][idx]
    header = f"📖 <b>{ticket['title']} — Вопрос {idx + 1}</b>"
    body = f"{header}\n{tb.DIVIDER}\n\n<b>{q['title']}</b>\n\n{q['answer']}"
    await tb.safe_edit_text(callback.message, body, parse_mode="HTML", reply_markup=tb.get_chemistry_theory_question_keyboard(num, idx))

@router.callback_query(F.data == "chem_practice_tickets")
async def cb_chem_practice_tickets(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    await tb.safe_edit_text(
        callback.message,
        f"🧮 <b>Билеты практики</b>\n{tb.DIVIDER}\n\nВыбери билет:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_practice_tickets_keyboard()
    )

@router.callback_query(F.data.startswith("chem_practice_ticket:"))
async def cb_chem_practice_ticket(callback: CallbackQuery):
    await callback.answer()
    if not tb.chemistry_tickets_access_ok(callback.from_user.id):
        await tb.safe_edit_text(
            callback.message,
            tb.get_chemistry_tickets_locked_text(),
            parse_mode="HTML",
            reply_markup=tb.get_chemistry_tickets_locked_keyboard()
        )
        return
    num = callback.data.split(":")[1]
    ticket = tb.CHEMISTRY_PRACTICE_TICKETS.get(num)
    if not ticket:
        await callback.answer("Билет не найден", show_alert=True)
        return
    text = f"🧮 <b>{ticket['title']}</b>\n{tb.DIVIDER}\n\n{ticket['content']}"
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=tb.get_chemistry_practice_ticket_keyboard())

# ==================== ХИМИЯ - ЗАДАЧИ ====================
@router.callback_query(F.data == "chemistry_tasks")
async def cb_chemistry_tasks(callback: CallbackQuery):
    await callback.answer()
    total = sum(len(topic["tasks"]) for topic in tb.CHEMISTRY_TASKS.values())
    await tb.safe_edit_text(
        callback.message,
        f"📝 <b>Задачи по химии</b>\n{tb.DIVIDER}\n\nВсего задач: {total}. Выбери тему.",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_tasks_topics_keyboard()
    )

@router.callback_query(F.data.startswith("chemtask_topic:"))
async def cb_chemtask_topic(callback: CallbackQuery):
    await callback.answer()
    topic_num = callback.data.split(":")[1]
    topic = tb.CHEMISTRY_TASKS.get(topic_num)
    if not topic:
        await callback.answer("Тема не найдена", show_alert=True)
        return
    text = (
        f"📂 <b>{escape(topic['title'])}</b>\n{tb.DIVIDER}\n\n"
        f"{escape(topic.get('intro', ''))}\n\n"
        f"Задач в теме: {len(topic['tasks'])}"
    )
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=tb.get_chemistry_task_topic_keyboard(topic_num))

@router.callback_query(F.data.startswith("chemtask_formulas:"))
async def cb_chemtask_formulas(callback: CallbackQuery):
    await callback.answer()
    topic_num = callback.data.split(":")[1]
    topic = tb.CHEMISTRY_TASKS.get(topic_num)
    if not topic:
        await callback.answer("Тема не найдена", show_alert=True)
        return
    parts = [f"📂 <b>{escape(topic['title'])}</b>\n{tb.DIVIDER}"]
    parts.extend(f"<b>{label}</b>\n{escape(topic[key])}" for key, label in chemistry_tasks.TOPIC_FIELDS)
    text = "\n\n".join(parts)
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=tb.get_chemistry_formulas_keyboard(topic_num))

@router.callback_query(F.data.startswith("chemtask_list:"))
async def cb_chemtask_list(callback: CallbackQuery):
    await callback.answer()
    topic_num = callback.data.split(":")[1]
    topic = tb.CHEMISTRY_TASKS.get(topic_num)
    if not topic:
        await callback.answer("Тема не найдена", show_alert=True)
        return
    text = f"📋 <b>{topic['title']} — список задач</b>\n{tb.DIVIDER}\n\nВыбери задачу:"
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=tb.get_chemistry_task_list_keyboard(topic_num))

def _find_chemistry_task(topic_num: str, task_num: int):
    tasks = tb.CHEMISTRY_TASKS.get(topic_num, {}).get("tasks", [])
    return next((task for task in tasks if task["num"] == task_num), None)


@router.callback_query(F.data.regexp(r"^chemtask_show:\d+:\d+$"))
async def cb_chemtask_show(callback: CallbackQuery):
    _, topic_num, task_num_s = callback.data.split(":")
    task_num = int(task_num_s)
    task = _find_chemistry_task(topic_num, task_num)
    if not task:
        await callback.answer("Задача не найдена", show_alert=True)
        return
    await callback.answer()
    parts = [f"📝 <b>{escape(chemistry_tasks.task_title(task))}</b>\n{tb.DIVIDER}"]
    parts.extend(f"<b>{label}</b>\n{escape(task[key])}" for key, label in chemistry_tasks.TASK_FIELDS)
    parts.append(f"<i>{escape(task['source'])}</i>")
    links = chemistry_tasks.reference_links(task)
    if links:
        parts.append("<b>Справочные источники</b>\n" + "\n".join(links))
    text = "\n\n".join(parts)
    await tb.safe_edit_text(
        callback.message, text, parse_mode="HTML", link_preview_options=LinkPreviewOptions(is_disabled=True),
        reply_markup=tb.get_chemistry_task_detail_keyboard(topic_num, task_num),
    )


@router.callback_query(F.data.regexp(r"^chemtask_media:\d+:\d+$"))
async def cb_chemtask_media(callback: CallbackQuery):
    _, topic_num, task_num = callback.data.split(":")
    task = _find_chemistry_task(topic_num, int(task_num))
    if not task or not task.get("media") or not isinstance(callback.message, Message):
        await callback.answer("Иллюстрация не найдена", show_alert=True)
        return
    await callback.answer()
    for media in task["media"]:
        await callback.message.answer_photo(FSInputFile(media["path"]), caption=media["caption"])

# ==================== ХИМИЯ - ЛАБОРАТОРНЫЕ РАБОТЫ ====================
@router.callback_query(F.data == "chemistry_labs")
async def cb_chemistry_labs(callback: CallbackQuery):
    await callback.answer()
    await tb.safe_edit_text(
        callback.message,
        f"🧪 <b>Лабораторные работы по химии</b>\n{tb.DIVIDER}\n\nВыбери лабораторную работу:",
        parse_mode="HTML",
        reply_markup=tb.get_labs_keyboard()
    )

@router.callback_query(F.data.startswith("lab:"))
async def cb_show_lab(callback: CallbackQuery):
    await callback.answer()
    lab_num = int(callback.data.split(":")[1])
    lab = next((entry for entry in tb.CHEMISTRY_LABS["labs"] if entry["number"] == lab_num), None)
    if not lab:
        await callback.answer("Лабораторная работа не найдена", show_alert=True)
        return
    text = (
        f"🧪 <b>Лабораторная работа {lab['number']}</b>\n"
        f"{tb.DIVIDER}\n\n"
        f"<b>Тема:</b> {lab.get('theme', '')}\n\n"
        f"<b>Условие:</b>\n{lab.get('condition', '')}"
    )
    builder = InlineKeyboardBuilder()
    if lab.get("experiments"):
        builder.button(text="🔬 Опыты", callback_data=f"lab_exp:{lab_num}")
    if lab.get("calculations"):
        builder.button(text="📐 Расчёты", callback_data=f"lab_calc:{lab_num}")
    if lab.get("summary"):
        builder.button(text="📝 Кратко (конспект)", callback_data=f"lab_summary:{lab_num}")
    builder.button(text="🖼 Авторский разбор", callback_data=f"lab_review:{lab_num}")
    builder.button(text="🔙 Назад к лабам", callback_data="chemistry_labs")
    builder.adjust(1)
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("lab_review:"))
async def cb_lab_review(callback: CallbackQuery):
    try:
        lab_num = int(callback.data.split(":")[1])
    except (IndexError, ValueError):
        await callback.answer("Некорректный номер лабораторной работы", show_alert=True)
        return

    lab = next((entry for entry in tb.CHEMISTRY_LABS["labs"] if entry["number"] == lab_num), None)
    image_path = os.path.join(CHEMISTRY_LAB_REVIEWS_DIR, f"lab_{lab_num}_author_review.png")
    if not lab or not os.path.isfile(image_path):
        await callback.answer("Авторский разбор не найден", show_alert=True)
        return

    await callback.answer()
    await callback.message.answer_document(
        FSInputFile(image_path, filename=f"Авторский разбор — лабораторная работа {lab_num}.png"),
        caption=(
            "🖼 Авторский разбор лабораторной работы от Лилии\n"
            f"Лабораторная работа {lab_num}: {lab.get('theme', '')}\n\n"
            "PNG 300 dpi без сжатия.\n\n"
            "ALMAZ-BOT"
        ),
    )


@router.callback_query(F.data.startswith("lab_summary:"))
async def cb_lab_summary(callback: CallbackQuery):
    await callback.answer()
    lab_num = int(callback.data.split(":")[1])
    lab = next((entry for entry in tb.CHEMISTRY_LABS["labs"] if entry["number"] == lab_num), None)
    if not lab or not lab.get("summary"):
        await callback.answer("Конспект не найден", show_alert=True)
        return
    text = f"📝 <b>Кратко — Лабораторная работа {lab_num}</b>\n{tb.DIVIDER}\n\n{lab['summary']}"
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data=f"lab:{lab_num}")
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("lab_exp:"))
async def cb_lab_experiments(callback: CallbackQuery):
    await callback.answer()
    lab_num = int(callback.data.split(":")[1])
    lab = next((entry for entry in tb.CHEMISTRY_LABS["labs"] if entry["number"] == lab_num), None)
    if not lab or not lab.get("experiments"):
        await callback.answer("Опыты не найдены", show_alert=True)
        return
    text = f"🔬 <b>Опыты — Лабораторная работа {lab_num}</b>\n{tb.DIVIDER}\n\n"
    for exp in lab["experiments"]:
        text += f"<b>{exp.get('name', '')}</b>\n{exp.get('description', '')}\n\n"
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data=f"lab:{lab_num}")
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=builder.as_markup())

@router.callback_query(F.data.startswith("lab_calc:"))
async def cb_lab_calculations(callback: CallbackQuery):
    await callback.answer()
    lab_num = int(callback.data.split(":")[1])
    lab = next((entry for entry in tb.CHEMISTRY_LABS["labs"] if entry["number"] == lab_num), None)
    if not lab or not lab.get("calculations"):
        await callback.answer("Расчёты не найдены", show_alert=True)
        return
    text = f"📐 <b>Расчёты — Лабораторная работа {lab_num}</b>\n{tb.DIVIDER}\n\n{lab['calculations']}"
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data=f"lab:{lab_num}")
    await tb.safe_edit_text(callback.message, text, parse_mode="HTML", reply_markup=builder.as_markup())


# ==================== ХИМИЯ — ГЛАВНОЕ МЕНЮ / СКАЧИВАНИЕ ====================
@router.callback_query(F.data == "menu_chemistry")
async def cb_menu_chemistry(callback: CallbackQuery):
    await callback.answer()
    await tb.safe_edit_text(
        callback.message,
        f"🧪 <b>Химия</b>\n{tb.DIVIDER}\n\nВыбери раздел:",
        parse_mode="HTML",
        reply_markup=tb.get_chemistry_menu()
    )

@router.callback_query(F.data == "download_chemistry_labs")
async def cb_download_chemistry_labs(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer_document(
        tb.build_chemistry_labs_file(),
        caption=f"📄 Все лабораторные работы по химии.\n\n@{tb.BOT_USERNAME}"
    )

@router.callback_query(F.data == "download_chemistry_tasks")
async def cb_download_chemistry_tasks(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer_document(
        tb.build_chemistry_tasks_file(),
        caption=f"📄 Все задачи по химии.\n\n@{tb.BOT_USERNAME}"
    )
