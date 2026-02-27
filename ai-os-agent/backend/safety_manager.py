"""Safety checks and confirmations"""

from pathlib import Path

from .config import RESTRICTED_FOLDERS


class SafetyManager:
    def __init__(self):
        self.restricted_folders = RESTRICTED_FOLDERS

    def check_action_safety(self, action):
        action_type = action.get("type")
        operation = (action.get("action") or "").lower()

        destructive_operations = ["delete", "remove", "format", "shutdown", "restart"]

        if any(op in operation for op in destructive_operations):
            return True, True, "This action is destructive and requires confirmation"

        if action_type == "file_operation":
            source = str(action.get("source", ""))
            destination = str(action.get("destination", ""))

            for restricted in self.restricted_folders:
                if restricted and (restricted in source or restricted in destination):
                    return False, False, f"Access to {restricted} is restricted"

        if "send" in operation or "email" in operation:
            return True, True, "Sending requires confirmation"

        if "modify" in operation or "change" in operation:
            if "system" in str(action).lower():
                return True, True, "System changes require confirmation"

        return True, False, ""

    def validate_file_path(self, path):
        path = Path(path).resolve()
        for restricted in self.restricted_folders:
            if str(path).startswith(str(restricted)):
                return False
        return True
