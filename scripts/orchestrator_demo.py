
from backend.orchestrator import Orchestrator

orchestrator = Orchestrator()

result = orchestrator.run(
    "Research how artificial intelligence improves cybersecurity"
)

print("\n========== ORBTIX TEST ==========")
print("Status:", result["status"])
print("Task:", result["task"])
print("Execution order:", result["execution_order"])

print("\n========== FINAL REPORT ==========")
print(result["final_report"])


print("\n========== END ==========")
