"""
ORBITX - Main Entry Point
"""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import Database
from backend.orchestrator import Orchestrator


def main() -> None:
    print("=" * 50)
    print("             ORBTIX AI SYSTEM")
    print("=" * 50)

    task = input("\nEnter your research task: ").strip()

    if not task:
        print("Error: Task cannot be empty.")
        return

    database = Database()
    if hasattr(database, "initialize") and callable(database.initialize):
        database.initialize()

    orchestrator = Orchestrator()

    print("\nRunning ORBTIX agents...\n")

    result = orchestrator.run(task)

    try:
        run_id = database.save_run(result)
        saved_message = f"\nRun saved to database (ID: {run_id})."
    except Exception as error:
        saved_message = f"\nWarning: Could not save run to database: {error}"

    print("\n========== FINAL RESULT ==========")
    print("Status:", result.get("status", "unknown"))

    if result.get("status") == "error":
        print("Stage:", result.get("stage", "unknown"))
        print("Error:", result.get("error", "Unknown error"))

    print("\nReport:")
    print(result.get("final_report", {}))

    print(saved_message)
    print("=" * 50)


if __name__ == "__main__":
    main()