"""File operations helpers.

The actual execution is performed by CommandExecutor; this is a placeholder for future richer logic.
"""

from pathlib import Path

from .safety_manager import SafetyManager


class FileManager:
    def __init__(self, safety_manager=None):
        self.safety = safety_manager or SafetyManager()

    def is_path_allowed(self, path: str) -> bool:
        return self.safety.validate_file_path(Path(path))
