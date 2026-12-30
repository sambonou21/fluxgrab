"""Persistent settings + download history for FluxGrab."""
from __future__ import annotations

import json
import os
from typing import Any

APP_NAME = "FluxGrab"
DEFAULT_FORMAT = "best"
HISTORY_LIMIT = 500


def config_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def config_path() -> str:
    return os.path.join(config_dir(), "config.json")


def default_download_dir() -> str:
    downloads = os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(downloads):
        downloads = os.path.expanduser("~")
    return os.path.join(downloads, "FluxGrab")


def defaults() -> dict[str, Any]:
    return {
        "theme": "light",
        "output_dir": default_download_dir(),
        "format": DEFAULT_FORMAT,
        "playlist": False,
        "subtitles": False,
        "concurrency": 2,
        "history": [],
    }


def load() -> dict[str, Any]:
    data = defaults()
    try:
        with open(config_path(), "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, dict):
            for key in data:
                if key in raw:
                    data[key] = raw[key]
    except (OSError, ValueError):
        pass
    if data.get("theme") not in ("light", "dark"):
        data["theme"] = "light"
    if data.get("format") not in ("best", "best_any", "1080p", "720p", "480p", "mp3", "m4a"):
        data["format"] = DEFAULT_FORMAT
    try:
        data["concurrency"] = max(1, min(4, int(data.get("concurrency", 2))))
    except (TypeError, ValueError):
        data["concurrency"] = 2
    if not isinstance(data.get("history"), list):
        data["history"] = []
    return data


def save(data: dict[str, Any]) -> None:
    history = data.get("history", [])
    if isinstance(history, list) and len(history) > HISTORY_LIMIT:
        data["history"] = history[-HISTORY_LIMIT:]
    tmp = config_path() + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, config_path())
    except OSError:
        pass
