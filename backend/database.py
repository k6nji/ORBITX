
import json
import sqlite3

from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import contextmanager


class Database:

    def __init__(self, db_path: Optional[str] = None):

        if db_path is None:
            project_root = Path(__file__).resolve().parent.parent
            db_path = project_root / "orbtix.db"

        self.db_path = str(db_path)
        self.initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.db_path, timeout=10)

        try:
            yield connection
            connection.commit()

        except Exception:
            connection.rollback()
            raise

        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    result_json TEXT NOT NULL
                )
            """)

    def save_run(self, result: Dict[str, Any]) -> int:

        if not isinstance(result, dict):
            raise TypeError("Result must be a dictionary.")

        task = result.get("task")

        if not isinstance(task, str) or not task.strip():
            raise ValueError("Result must contain a valid task.")

        status = result.get("status", "unknown")

        if not isinstance(status, str):
            raise TypeError("Status must be a string.")

        result_json = json.dumps(result, ensure_ascii=False)

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO runs (task, status, result_json)
                VALUES (?, ?, ?)
                """,
                (task, status, result_json)
            )

            return cursor.lastrowid

    def get_run(self, run_id: int) -> Optional[Dict[str, Any]]:

        with self._connect() as connection:
            connection.row_factory = sqlite3.Row

            row = connection.execute(
                """
                SELECT id, task, status, created_at, result_json
                FROM runs
                WHERE id = ?
                """,
                (run_id,)
            ).fetchone()

        if row is None:
            return None

        return {
            "id": row["id"],
            "task": row["task"],
            "status": row["status"],
            "created_at": row["created_at"],
            "result": json.loads(row["result_json"])
        }

    def get_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:

        if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
            raise ValueError("Limit must be a positive integer.")

        with self._connect() as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute(
                """
                SELECT id, task, status, created_at, result_json
                FROM runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [
            {
                "id": row["id"],
                "task": row["task"],
                "status": row["status"],
                "created_at": row["created_at"],
                "result": json.loads(row["result_json"])
            }
            for row in rows
        ]

    def delete_run(self, run_id: int) -> bool:

        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM runs WHERE id = ?",
                (run_id,)
            )

            return cursor.rowcount > 0
