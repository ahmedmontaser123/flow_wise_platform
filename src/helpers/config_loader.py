import json
from pathlib import Path
from typing import Any

from helpers.ats_config import DEFAULT_ORDINALS


# ============================================================
# 9. CONFIGURATION LOADER
# ============================================================

def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config = {
        "ordinals": {
            key: dict(value)
            for key, value in DEFAULT_ORDINALS.items()
        },
        "numeric_mode": {},
    }

    if not path:
        return config

    with open(path, encoding="utf-8") as file:
        user_config = json.load(file)

    for key, value in (
        user_config.get("ordinals") or {}
    ).items():
        config["ordinals"][key.lower()] = value

    for key, value in (
        user_config.get("numeric_mode") or {}
    ).items():
        config["numeric_mode"][key.lower()] = value

    return config
