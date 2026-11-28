from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agent.manager import ManagerAgent


def main() -> None:
    manager = ManagerAgent()

    result = manager.run(
        "Research how artificial intelligence improves cybersecurity"
    )

    print("Manager Status:", result["status"])
    print("Task:", result["task"])
    print("Execution Order:", result["execution_order"])

    print("\nExecution Plan:")
    for step in result["plan"]:
        print(f"{step['step']} - {step['agent']}")
        print(step["objective"])


if __name__ == "__main__":
    main()