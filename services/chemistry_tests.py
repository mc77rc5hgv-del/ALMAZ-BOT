"""The first-year chemistry test bank, shared by Telegram and the Mini App."""

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SECTION_ID = "tests"
_BANK = json.loads((ROOT / "chemistry_tests.json").read_text(encoding="utf-8"))
GROUPS = _BANK["groups"]
GROUP_BY_ID = {group["id"]: group for group in GROUPS}
QUESTIONS = {
    question["id"]: (group, index, question)
    for group in GROUPS
    for index, question in enumerate(group["questions"])
}
_LEGACY_GROUPS = {old_id: QUESTIONS[old_id][:2] for old_id in _BANK["legacy_groups"]}


def resolve_group(group_id: str) -> tuple[dict, int] | None:
    """Keep earlier block links starting at the same question in its new topic."""
    if group_id in GROUP_BY_ID:
        return GROUP_BY_ID[group_id], 0
    return _LEGACY_GROUPS.get(group_id)
