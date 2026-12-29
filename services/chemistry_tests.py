"""The first-year chemistry test bank, shared by Telegram and the Mini App."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECTION_ID = "tests"
GROUPS = json.loads((ROOT / "chemistry_tests.json").read_text(encoding="utf-8"))["groups"]
GROUP_BY_ID = {group["id"]: group for group in GROUPS}
QUESTIONS = {
    question["id"]: (group, index, question)
    for group in GROUPS
    for index, question in enumerate(group["questions"])
}
