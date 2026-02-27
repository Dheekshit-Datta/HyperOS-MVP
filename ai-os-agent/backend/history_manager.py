"""History access and future undo support"""

from .database import Database


class HistoryManager:
    def __init__(self, db=None):
        self.db = db or Database()

    def recent(self, limit=50):
        return self.db.get_command_history(limit)
