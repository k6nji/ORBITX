
from agent.manager import ManagerAgent

manager = ManagerAgent()

result = manager.run(
    "Research how artificial intelligence improves cybersecurity"
)

print("Manager Status:", result["status"])
print("Task:", result["task"])
print("Execution Order:", result["execution_order"])

print("\nExecution Plan:")

for step in result["plan"]:
    print(step["step"], "-", step["agent"])
    print(step["objective"])
