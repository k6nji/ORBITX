from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional


class Database:

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            env_db_path = os.getenv("ORBITX_DB_PATH")
            if env_db_path:
                db_path = env_db_path
            else:
                project_root = Path(__file__).resolve().parent.parent
                db_path = project_root / "orbitx.db"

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

    @staticmethod
    def _validate_positive_int(value: Any, name: str) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"{name} must be a positive integer.")
        return value

    @staticmethod
    def _parse_result_json(raw_json: str) -> Dict[str, Any]:
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict):
                return parsed
            return {"data": parsed}
        except json.JSONDecodeError as exc:
            return {
                "status": "error",
                "error": f"Invalid stored JSON payload: {exc}",
            }

    def initialize(self) -> None:
        db_file = Path(self.db_path)
        if db_file.parent and str(db_file.parent) not in ("", "."):
            db_file.parent.mkdir(parents=True, exist_ok=True)

        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    result_json TEXT NOT NULL
                )
                """
            )

    def save_run(self, result: Dict[str, Any]) -> int:
        if not isinstance(result, dict):
            raise TypeError("Result must be a dictionary.")

        task = result.get("task")
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Result must contain a valid task.")

        status = result.get("status", "unknown")
        if not isinstance(status, str) or not status.strip():
            raise ValueError("Status must be a non-empty string.")

        clean_task = task.strip()
        clean_status = status.strip()
        result_json = json.dumps(result, ensure_ascii=False)

        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO runs (task, status, result_json)
                VALUES (?, ?, ?)
                """,
                (clean_task, clean_status, result_json),
            )
            return int(cursor.lastrowid)

    def get_run(self, run_id: int) -> Optional[Dict[str, Any]]:
        valid_id = self._validate_positive_int(run_id, "run_id")

        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT id, task, status, created_at, result_json
                FROM runs
                WHERE id = ?
                """,
                (valid_id,),
            ).fetchone()

        if row is None:
            return None

        return {
            "id": row["id"],
            "task": row["task"],
            "status": row["status"],
            "created_at": row["created_at"],
            "result": self._parse_result_json(row["result_json"]),
        }

    def get_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        valid_limit = self._validate_positive_int(limit, "limit")

        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                """
                SELECT id, task, status, created_at, result_json
                FROM runs
                ORDER BY id DESC
                LIMIT ?
                """,
                (valid_limit,),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "task": row["task"],
                "status": row["status"],
                "created_at": row["created_at"],
                "result": self._parse_result_json(row["result_json"]),
            }
            for row in rows
        ]

    def delete_run(self, run_id: int) -> bool:
        valid_id = self._validate_positive_int(run_id, "run_id")

        with self._connect() as connection:
            cursor = connection.execute(
                "DELETE FROM runs WHERE id = ?",
                (valid_id,),
            )
            return cursor.rowcount > 0