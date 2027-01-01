"""Shared labels for the chemistry problem bank."""

SECTION_ID = "tasks"

TOPIC_FIELDS = (("formulas", "Формулы и правила"), ("algorithm", "Алгоритм"))
TASK_FIELDS = (
    ("condition", "Условие"),
    ("rules", "Формулы и правила"),
    ("algorithm", "Алгоритм"),
    ("solution", "Решение"),
    ("answer", "Ответ"),
)


def task_title(task: dict) -> str:
    return f"№ {task['num']}. {task['title']}"
