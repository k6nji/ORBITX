from backend.database import Database

# Create the database
db = Database()


# Create sample execution result
sample_result = {
    "project": "ORBTIX",
    "task": "Test database storage",
    "status": "completed",
    "final_report": {
        "summary": "Database test successful.",
        "key_findings": ["SQLite is working."]
    }
}

# Save the result
run_id = db.save_run(sample_result)

print("========== DATABASE TEST ==========")
print("Database created successfully!")
print("Saved Run ID:", run_id)

# Retrieve the saved result
saved_run = db.get_run(run_id)

print("\nRetrieved Task:", saved_run["task"])
print("Retrieved Status:", saved_run["status"])

# Retrieve recent executions
recent_runs = db.get_recent_runs(limit=5)

print("\nRecent Runs:", len(recent_runs))
print("\n========== TEST COMPLETED ==========")
