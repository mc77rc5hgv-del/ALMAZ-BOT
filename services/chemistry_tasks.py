"""Shared presentation fields for the chemistry problem bank."""

from html import escape

SECTION_ID = "tasks"

TOPIC_FIELDS = (("formulas", "Формулы и правила"), ("algorithm", "Алгоритм"))
TASK_CONDITION_FIELDS = (("condition", "Условие"),)
TASK_GUIDANCE_FIELDS = (
    ("rules", "Формулы и правила"),
    ("algorithm", "Алгоритм"),
)
TASK_SOLUTION_FIELDS = (
    ("solution", "Решение"),
    ("answer", "Ответ"),
    ("check", "Проверка результата"),
)
TASK_FIELDS = TASK_CONDITION_FIELDS + TASK_GUIDANCE_FIELDS + TASK_SOLUTION_FIELDS


def task_title(task: dict) -> str:
    return f"№ {task['num']}. {task['title']}"


def reference_links(task: dict) -> list[str]:
    return [
        f'<a href="{escape(reference["url"])}">{escape(reference["label"])}</a>'
        for reference in task.get("references", [])
        if reference["url"].startswith("https://")
    ]
