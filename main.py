
"""
ORBTIX - Main Entry Point
"""

from backend.orchestrator import Orchestrator
from backend.database import Database


def main():
    print("=" * 50)
    print("             ORBTIX AI SYSTEM")
    print("=" * 50)

    task = input("\nEnter your research task: ").strip()

    if not task:
        print("Error: Task cannot be empty.")
        return


    database = Database()
    database.initialize()

    orchestrator = Orchestrator()

    print("\nRunning ORBTIX agents...\n")

    result = orchestrator.run(task)

    database.save_run(result)

    print("\n========== FINAL RESULT ==========")
    print("Status:", result["status"])
    print("\nReport:")
    print(result["final_report"])

    print("\nRun saved to database.")
    print("=" * 50)


if __name__ == "__main__":
    main()
