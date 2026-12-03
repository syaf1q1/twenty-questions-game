"""One settings loader for everyone.

A setting is read, in this order, from:
  1. environment variables (developers: .env is loaded into the environment when it exists)
  2. settings.json in the player's data folder (the installed game: written by the first-run pop-up)

Setting names are the same everywhere (see .env.example).

Data folder (database, settings.json, e-mail outbox):
  - TWENTY_DATA_DIR if set
  - installed game:  Windows %APPDATA%\\TwentyQuestions,  Linux ~/.config/twenty-questions
  - from source:     <project>/data
"""

import json
import logging
import os
import re
import sys
import threading
from pathlib import Path

from dotenv import load_dotenv

APP_NAME = "TwentyQuestions"
LINUX_NAME = "twenty-questions"
ROOT = Path(__file__).resolve().parents[1]

if (ROOT / ".env").exists():
    load_dotenv(ROOT / ".env")

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(name)s : %(message)s")
log = logging.getLogger("twenty.settings")


def installed() -> bool:
    """True inside the packaged game (PyInstaller)."""
    return bool(getattr(sys, "frozen", False))


def data_dir() -> Path:
    if os.environ.get("TWENTY_DATA_DIR"):
        folder = Path(os.environ["TWENTY_DATA_DIR"])
    elif installed():
        if sys.platform == "win32":
            folder = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / APP_NAME
        else:
            folder = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / LINUX_NAME
    else:
        folder = ROOT / "data"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def settings_file() -> Path:
    return data_dir() / "settings.json"


def web_dir() -> Path:
    """The built page (nuxt generate), served by the backend in the installed game."""
    if installed():
        return Path(getattr(sys, "_MEIPASS", ROOT)) / "web"
    return ROOT / "frontend" / ".output" / "public"


# ---------- settings.json ----------

_lock = threading.Lock()
_cache: tuple[float, dict] | None = None


def _file_values() -> dict:
    global _cache
    path = settings_file()
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return {}
    if _cache and _cache[0] == stamp:
        return _cache[1]
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        log.warning("Could not read %s, ignoring it.", path)
        values = {}
    _cache = (stamp, values if isinstance(values, dict) else {})
    return _cache[1]


def get(name: str, default: str = "") -> str:
    """A setting from the environment, else settings.json, else the default. Empty counts as missing."""
    value = os.environ.get(name, "").strip()
    if value:
        return value
    value = str(_file_values().get(name, "") or "").strip()
    return value or default


def setting(name: str) -> str:
    value = get(name)
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to {ROOT / '.env'} or enter it in the game's Settings.")
    return value


def save(values: dict) -> None:
    """Merge values into settings.json (only the player can read it). Empty values remove a setting."""
    global _cache
    with _lock:
        current = dict(_file_values())
        for key, value in values.items():
            if value in (None, ""):
                current.pop(key, None)
            else:
                current[key] = str(value)
        path = settings_file()
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(current, indent=2), encoding="utf-8")
        if os.name == "posix":
            os.chmod(tmp, 0o600)  # owner only (on Windows the user's AppData folder is already private)
        os.replace(tmp, path)
        _cache = None


def mask(secret: str) -> str | None:
    """Only the last four characters, for showing a saved key."""
    return f"••••{secret[-4:]}" if secret else None


# ---------- helpers used by the game ----------

def openai_setting():
    return {"api_key": setting("OPENAI_API_KEY"), "model": get("OPENAI_MODEL", "gpt-4o-mini")}


def prices():
    try:
        return {"input": float(setting("OPENAI_PRICE_INPUT_PER_M")),
                "output": float(setting("OPENAI_PRICE_OUTPUT_PER_M"))}
    except (RuntimeError, ValueError):
        return None


def clean_text(text: str):
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text)).strip()
