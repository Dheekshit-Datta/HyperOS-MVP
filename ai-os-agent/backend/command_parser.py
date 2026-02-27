"""Command parser (lightweight)

This module is intentionally minimal: the primary parsing is delegated to the LLM.
"""


def normalize_user_command(text: str) -> str:
    return (text or "").strip()
