"""Start one ALMAZ Railway service and restore its initial state onto an empty volume."""

import base64
import json
import os
import sqlite3
import sys
import tempfile
import zlib
from contextlib import closing
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def verify_stats(path):
    value = json.loads(path.read_bytes())
    if not isinstance(value, dict) or not isinstance(value.get("total_users"), list):
        raise RuntimeError("The initial bot statistics must contain a user list")


def verify_learning(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise RuntimeError("The initial learning database failed its integrity check")


def restore_once(path, variable, verify):
    encoded = os.environ.pop(variable, "")
    if path.exists() or not encoded:
        return
    data = zlib.decompress(base64.b64decode(encoded, validate=True))
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as target:
        pending = Path(target.name)
        try:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())
        except OSError:
            target.close()
            pending.unlink(missing_ok=True)
            raise
    try:
        verify(pending)
        try:
            os.link(pending, path)
        except FileExistsError:
            return
    finally:
        pending.unlink(missing_ok=True)
    print(f"Restored initial {path.name} to the persistent volume", flush=True)


def main():
    mode = os.environ.get("BOT_SYNC_MODE", "").strip()
    storage = Path(os.environ["STATS_DIR"]).resolve()
    if mode == "owner":
        restore_once(storage / "stats.json", "ALMAZ_INITIAL_STATS_B64", verify_stats)
        os.execv(sys.executable, [sys.executable, str(ROOT / "telegram_bot.py")])  # noqa: S606 — fixed entry point, preserve process signals
    if mode == "gateway":
        learning = Path(os.environ.get("MINIAPP_LEARNING_DB") or storage / "miniapp_learning.sqlite3").resolve()
        restore_once(learning, "ALMAZ_INITIAL_LEARNING_B64", verify_learning)
        os.environ.setdefault("MINIAPP_DIST_DIR", str(ROOT / "miniapp" / "dist"))
        os.execv(sys.executable, [sys.executable, "-m", "web_api.run"])  # noqa: S606 — fixed entry point, preserve process signals
    raise SystemExit("Set BOT_SYNC_MODE to owner or gateway for this Railway service")


if __name__ == "__main__":
    main()
