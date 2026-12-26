"""Examples shared by Telegram and the Mini App."""
import json
from pathlib import Path

with (Path(__file__).resolve().parents[1] / "catalog" / "study_preview.json").open(encoding="utf-8") as file:
    _data = json.load(file)

ANATOMY_SAMPLES = tuple(_data["anatomy"])
HISTOLOGY_SAMPLE = _data["histology"]
HISTOLOGY_SAMPLE_IMAGE = (HISTOLOGY_SAMPLE or {}).get("image", "")
