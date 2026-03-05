"""
Application configuration settings.
Separates sensitive/configurable values from source code.
"""
import os
import json

CONFIG_FILE = "Z_Files/app_config.json"

# Default settings
_DEFAULTS = {
    "password": "2002"
}


def _load_config():
    """Loads config from JSON file, creating it with defaults if not found."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    # Create config file with defaults
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(_DEFAULTS, f, indent=4, ensure_ascii=False)
    return _DEFAULTS.copy()


_config = _load_config()

PASSWORD = _config.get("password", _DEFAULTS["password"])
