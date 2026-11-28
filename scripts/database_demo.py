from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import Database


def main() -> None:
    db = Database()

    sample_result = {
        "project": "ORBITX",
        "task": "Test database storage",
        "status": "completed",
        "final_report": {
            "summary": "Database test successful.",
            "key_findings": ["SQLite is working."],
        },
    }

    run_id = db.save_run(sample_result)

    print("========== DATABASE TEST ==========")
    print("Database created successfully!")
    print("Saved Run ID:", run_id)

    saved_run = db.get_run(run_id)
    if saved_run is None:
        print("\nWarning: Saved run could not be retrieved.")
    else:
        print("\nRetrieved Task:", saved_run["task"])
        print("Retrieved Status:", saved_run["status"])

    recent_runs = db.get_recent_runs(limit=5)
    print("\nRecent Runs:", len(recent_runs))
    print("\n========== TEST COMPLETED ==========")


if __name__ == "__main__":
    main()