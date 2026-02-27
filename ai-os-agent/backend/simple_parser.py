"""Simple pattern-based parser used as a fallback when Mistral is unavailable."""

import re


def parse_command_simple(user_input: str):
    text = (user_input or "").lower().strip()

    if not text:
        return {
            "understood": "",
            "category": "unknown",
            "confidence": 0.0,
            "needs_clarification": True,
            "clarification_question": "Please provide a command.",
            "method": "pattern_match_failed",
        }

    if any(word in text for word in ("open", "launch", "start")):
        apps = {
            "notepad": "notepad",
            "calculator": "calculator",
            "calc": "calculator",
            "chrome": "chrome",
            "firefox": "firefox",
            "edge": "edge",
            "word": "word",
            "excel": "excel",
            "vscode": "vscode",
            "code": "vscode",
            "paint": "mspaint",
        }
        for keyword, app in apps.items():
            if keyword in text:
                return {
                    "understood": f"Open {app}",
                    "category": "app_control",
                    "confidence": 1.0,
                    "actions": [{"type": "app_control", "action": "open", "app_name": app}],
                    "requires_confirmation": False,
                    "estimated_time": "<1 second",
                    "method": "pattern_match",
                }

    if any(word in text for word in ("close", "quit", "exit")):
        apps = ("notepad", "calculator", "chrome", "firefox", "edge")
        for app in apps:
            if app in text:
                return {
                    "understood": f"Close {app}",
                    "category": "app_control",
                    "confidence": 1.0,
                    "actions": [{"type": "app_control", "action": "close", "app_name": app}],
                    "requires_confirmation": False,
                    "method": "pattern_match",
                }

    if "volume" in text or "sound" in text:
        match = re.search(r"(\d+)", text)
        if match:
            value = max(0, min(100, int(match.group(1))))
            return {
                "understood": f"Set volume to {value}%",
                "category": "system_control",
                "confidence": 1.0,
                "actions": [{"type": "system_control", "action": "volume", "value": value}],
                "requires_confirmation": False,
                "method": "pattern_match",
            }

    if "create" in text and ("folder" in text or "directory" in text):
        match = re.search(
            r'(?:folder|directory)\s+(?:called|named)?\s*["\']?([a-zA-Z0-9._-]+)["\']?',
            text,
            re.IGNORECASE,
        )
        if match:
            folder_name = match.group(1)
            return {
                "understood": f"Create folder '{folder_name}'",
                "category": "file_operation",
                "confidence": 1.0,
                "actions": [
                    {
                        "type": "file_operation",
                        "action": "create",
                        "destination": f"C:\\Users\\kamal\\Desktop\\{folder_name}",
                    }
                ],
                "requires_confirmation": False,
                "method": "pattern_match",
            }

    if ("move" in text or "copy" in text) and "pdf" in text:
        action_type = "move" if "move" in text else "copy"
        return {
            "understood": f"{action_type.title()} PDF files from Downloads to Documents",
            "category": "file_operation",
            "confidence": 0.8,
            "actions": [
                {
                    "type": "file_operation",
                    "action": action_type,
                    "source": "C:\\Users\\kamal\\Downloads",
                    "destination": "C:\\Users\\kamal\\Documents",
                    "filters": {"extension": ".pdf"},
                }
            ],
            "requires_confirmation": True,
            "method": "pattern_match",
        }

    return {
        "understood": text,
        "category": "unknown",
        "confidence": 0.0,
        "needs_clarification": True,
        "clarification_question": (
            "I don't understand that command. Try: "
            "'open notepad', 'set volume to 50', or 'create folder TestFolder'."
        ),
        "method": "pattern_match_failed",
    }
