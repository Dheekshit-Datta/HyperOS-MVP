"""SQLite database management"""

import json
import sqlite3
from datetime import datetime

from .config import DB_PATH


class Database:
    def __init__(self):
        self.db_path = DB_PATH
        self.init_database()

    def init_database(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_input TEXT NOT NULL,
                interpreted_command TEXT,
                category TEXT,
                status TEXT,
                execution_time REAL,
                error_message TEXT
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS workflows (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT,
                steps TEXT NOT NULL,
                trigger_type TEXT,
                trigger_value TEXT,
                created_at TEXT NOT NULL,
                last_run TEXT
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        conn.commit()
        conn.close()

    def add_command(
        self,
        user_input,
        interpreted_command,
        category,
        status,
        execution_time,
        error=None,
    ):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO commands (timestamp, user_input, interpreted_command, category, status, execution_time, error_message)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(),
                user_input,
                interpreted_command,
                category,
                status,
                execution_time,
                error,
            ),
        )

        conn.commit()
        command_id = cursor.lastrowid
        conn.close()
        return command_id

    def get_command_history(self, limit=50):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT * FROM commands
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            (limit,),
        )

        commands = cursor.fetchall()
        conn.close()
        return commands

    def save_workflow(self, name, description, steps, trigger_type=None, trigger_value=None):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        steps_json = json.dumps(steps)

        cursor.execute(
            """
            INSERT OR REPLACE INTO workflows (name, description, steps, trigger_type, trigger_value, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                description,
                steps_json,
                trigger_type,
                trigger_value,
                datetime.now().isoformat(),
            ),
        )

        conn.commit()
        conn.close()

    def update_workflow_last_run(self, name: str):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE workflows SET last_run = ? WHERE name = ?",
            (datetime.now().isoformat(), name),
        )
        conn.commit()
        conn.close()

    def get_workflows(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM workflows")
        workflows = cursor.fetchall()
        conn.close()
        return workflows

    def get_setting(self, key, default=None):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        result = cursor.fetchone()
        conn.close()

        return result[0] if result else default

    def set_setting(self, key, value):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT OR REPLACE INTO settings (key, value)
            VALUES (?, ?)
            """,
            (key, value),
        )

        conn.commit()
        conn.close()
