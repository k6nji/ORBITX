# ORBITX
### A Multi-Agent AI Research and Innovation System

ORBITX is a multi-agent AI system designed to coordinate specialized AI agents to perform research tasks, review research outputs, and generate structured analytical reports.

The project aims to build an intelligent research environment where multiple agents collaborate through an organized workflow, with each agent contributing a specific capability.

---

## Project Vision

Our vision is to create a collaborative AI research society in which specialized agents work together to explore ideas, analyze information, evaluate findings, and support innovation.

ORBITX aims to evolve into a flexible multi-agent environment that can support research, learning, problem-solving, and innovation.

## Current Features

The current prototype includes:

- **Manager Agent:** Receives tasks and creates an execution plan.
- **Researcher Agent:** Processes research tasks and generates structured research outputs through an AI model when configured.
- **Reviewer Agent:** Evaluates research output structure, completeness, and the presence of supporting evidence.
- **Analyst Agent:** Combines research and review results into a structured analytical report.
- **Orchestration System:** Coordinates the agents and manages the workflow.
- **Database:** Stores tasks and their results using SQLite.
- **Streamlit Dashboard:** Provides an interface for submitting tasks and viewing reports and task history.
- **Automated Tests:** Tests the main agents, database, LLM client, and orchestration workflow.

## Agent Workflow

The current workflow follows these stages:

1. The user submits a research task.
2. The Manager Agent creates an execution plan.
3. The Researcher Agent processes the task when an AI model is configured.
4. The Reviewer Agent evaluates the generated research output.
5. The Analyst Agent produces a structured analytical report.
6. The Orchestrator combines the results and returns the final task status.
7. The database stores the task and its results.

## Project Structure

```text
ORBITX/
│
├── agent/
│   ├── manager.py
│   ├── researcher.py
│   ├── reviewer.py
│   └── analyst.py
│
├── backend/
│   ├── orchestrator.py
│   ├── database.py
│   └── llm_client.py
│
├── frontend/
│   └── app.py
│
├── tests/
│   ├── test_agents.py
│   ├── test_database.py
│   ├── test_llm_client.py
│   ├── test_manager.py
│   └── test_orchestrator.py
│
├── main.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Technologies

- Python
- Streamlit
- SQLite
- Requests
- OpenAI-compatible Chat Completion API
- Unit Testing (`unittest`)

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/k6nji/ORBITX.git
cd ORBITX
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the virtual environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

## AI Model Configuration

ORBITX supports communication with an OpenAI-compatible Chat Completion API.

Configure the following environment variables:

| Variable | Description |
|---|---|
| `LLM_API_KEY` | API authentication key |
| `LLM_BASE_URL` | API base URL |
| `LLM_MODEL` | Model identifier |

Do not commit API keys or other private credentials to the repository.

The AI-powered research functionality requires a valid model configuration.

## Running the Application

Launch the Streamlit dashboard:

```bash
streamlit run frontend/app.py
```

## Running Tests

Run the automated test suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Current Limitations

ORBITX is an evolving prototype. Some capabilities are still under development:

- The external Search Tool is not yet integrated.
- Independent verification of source content and live URLs is not yet implemented.
- The Reviewer Agent currently performs structural checks and checks for the presence of evidence; it does not independently establish factual accuracy.
- AI-powered research requires a configured compatible model.

These limitations will be addressed as the project develops.

## Future Development

Planned improvements include:

- Integrating an external Search Tool.
- Adding source verification capabilities.
- Improving agent collaboration and task coordination.
- Expanding the number of specialized agents.
- Improving report generation and evaluation.
- Supporting more advanced research and innovation workflows.

## Project Status

**Development Stage:** Prototype

ORBITX is under active development as a multi-agent research and innovation system.

---

*Built by Team Kaivo.*