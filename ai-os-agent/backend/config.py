"""
Configuration and settings
"""

import os
from pathlib import Path
from dotenv import load_dotenv


def _load_env_file() -> str:
    """Load .env from project root or its parent. Returns loaded path or empty string."""
    base_dir = Path(__file__).resolve().parent.parent
    candidates = [base_dir / ".env", base_dir.parent / ".env", base_dir.parent.parent / ".env"]
    for candidate in candidates:
        if candidate.exists():
            load_dotenv(candidate)
            return str(candidate)
    return ""


LOADED_ENV_PATH = _load_env_file()


def _env_bool(name: str, default: bool = False) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y", "on"}


# API Keys
MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY", "")

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MODELS_DIR = BASE_DIR / "models"

# Database
DB_PATH = DATA_DIR / "commands.db"

# Agent Settings
MAX_RETRY_ATTEMPTS = int(os.getenv("MAX_RETRY_ATTEMPTS", "3"))
COMMAND_TIMEOUT = int(os.getenv("COMMAND_TIMEOUT", "30"))  # seconds
SCREENSHOT_INTERVAL = float(os.getenv("SCREENSHOT_INTERVAL", "1.5"))  # seconds

# Safety Settings
REQUIRE_CONFIRMATION = [
    "delete",
    "remove",
    "format",
    "shutdown",
    "restart",
    "send_email",
    "modify_system",
]

RESTRICTED_FOLDERS = [
    r"C:\\Windows",
    r"C:\\Program Files",
    "/System",
    "/usr/bin",
]

# UI Settings
GLOBAL_HOTKEY = os.getenv("GLOBAL_HOTKEY", "alt+space")
VOICE_ACTIVATION = os.getenv("VOICE_ACTIVATION", "hey agent")

# Backend Server
BACKEND_HOST = os.getenv("BACKEND_HOST", "127.0.0.1")
BACKEND_PORT = int(os.getenv("BACKEND_PORT", "5000"))

# Mistral Settings
MISTRAL_MODEL = os.getenv("MISTRAL_MODEL", "pixtral-12b-2409")
MISTRAL_MAX_TOKENS = int(os.getenv("MISTRAL_MAX_TOKENS", "2000"))
MISTRAL_TEMPERATURE = float(os.getenv("MISTRAL_TEMPERATURE", "0.1"))

# Observability
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
DEBUG_TRACE = _env_bool("DEBUG_TRACE", default=False)

# Feature flags
ENABLE_SCREEN_CONTEXT = _env_bool("ENABLE_SCREEN_CONTEXT", default=False)

# Command Categories
COMMAND_CATEGORIES = {
    "file": ["find", "move", "copy", "delete", "create", "rename"],
    "app": ["open", "close", "launch", "quit", "switch"],
    "window": ["maximize", "minimize", "resize", "arrange"],
    "system": ["volume", "brightness", "wifi", "bluetooth"],
    "workflow": ["create", "run", "schedule"],
}

# Supported Applications
SUPPORTED_APPS = [
    "chrome",
    "firefox",
    "edge",
    "vscode",
    "notepad",
    "word",
    "excel",
    "slack",
    "discord",
    "teams",
    "spotify",
    "vlc",
]
