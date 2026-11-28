from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.orchestrator import Orchestrator


def main() -> None:
    orchestrator = Orchestrator()

    result = orchestrator.run(
        "Research how artificial intelligence improves cybersecurity"
    )

    print("\n========== ORBTIX TEST ==========")
    print("Status:", result.get("status"))
    print("Task:", result.get("task"))
    print("Execution order:", result.get("execution_order"))

    if result.get("status") == "error":
        print("Failed stage:", result.get("stage"))
        print("Error:", result.get("error"))

    print("\n========== FINAL REPORT ==========")
    print(result.get("final_report"))

    print("\n========== END ==========")


if __name__ == "__main__":
    main()