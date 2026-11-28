from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.llm_client import LLMClient


def main() -> None:
    print("========== LLM CLIENT TEST ==========")

    client = LLMClient()
    print("Client created successfully!")
    print("Is configured:", client.is_configured())

    try:
        reply = client.chat([{"role": "user", "content": "Hello"}])
        print("Unexpected live reply:", reply)
    except RuntimeError as error:
        print("Expected message:", error)

    print("========== TEST COMPLETED ==========")


if __name__ == "__main__":
    main()