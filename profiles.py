"""
profiles.py
Save and load named setting profiles to/from a local JSON file.
"""

import json
import os

PROFILES_FILE = os.path.join(os.path.dirname(__file__), "profiles.json")


def load_all() -> dict:
    if not os.path.exists(PROFILES_FILE):
        return {}
    try:
        with open(PROFILES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_profile(name: str, settings: dict):
    all_profiles = load_all()
    all_profiles[name] = settings
    with open(PROFILES_FILE, "w", encoding="utf-8") as f:
        json.dump(all_profiles, f, indent=2)


def load_profile(name: str) -> dict | None:
    all_profiles = load_all()
    return all_profiles.get(name)


def delete_profile(name: str):
    all_profiles = load_all()
    if name in all_profiles:
        del all_profiles[name]
        with open(PROFILES_FILE, "w", encoding="utf-8") as f:
            json.dump(all_profiles, f, indent=2)


def list_profiles() -> list[str]:
    return list(load_all().keys())


# Default settings template
DEFAULT_SETTINGS = {
    "wpm_min": 60,
    "wpm_max": 100,
    "typo_rate": 5,           # percent chance per character
    "typo_fix": "fix_after",  # "none", "fix_immediate", "fix_after"
    "thinking_pauses": True,
    "burst_mode": True,
    "cap_slip": True,
    "double_tap": True,
    "countdown": 5,
    "line_by_line": False,
    "clipboard_inject": False,
    "mode": "normal",         # "normal" or "patch"
    "existing_text": "",
}