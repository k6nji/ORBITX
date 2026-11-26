
from backend.llm_client import LLMClient

print("========== LLM CLIENT TEST ==========")

client = LLMClient()

print("Client created successfully!")
print("Is configured:", client.is_configured())

try:
    client.chat([
        {"role": "user", "content": "Hello"}
    ])
except RuntimeError as error:
    print("Expected message:", error)

print("========== TEST COMPLETED ==========")
