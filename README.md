# ORBITX
### A Multi-Agent AI Research and Innovation System

**Live Demo:** https://orbitx-kaivo.streamlit.app/  
> The live web application is publicly accessible on both desktop and mobile browsers with no login required.

ORBITX is a multi-agent AI system designed to coordinate specialized AI agents to perform research tasks, review research outputs, and generate structured analytical reports.

The project aims to build an intelligent research environment where multiple agents collaborate through an organized workflow, with each agent contributing a specific capability.

---

## Project Vision

Our vision is to create a collaborative AI research society in which specialized agents work together to explore ideas, analyze information, evaluate findings, and support innovation.

ORBITX aims to evolve into a flexible multi-agent environment that can support research, learning, problem-solving, and innovation.

---

## Current Features

The current prototype includes:

- **Manager Agent:** Receives tasks, validates inputs, and creates an execution plan.
- **Researcher Agent:** Collects web evidence when a search service is configured and generates structured research outputs through a compatible AI model.
- **Reviewer Agent:** Evaluates research structure, URL usability, limitations reporting, and heuristic claim-to-evidence overlap while distinguishing full-page content from RSS metadata.
- **Analyst Agent:** Combines research and review results into a structured analytical report with key findings, evidence gaps, and recommendations.
- **Orchestration System:** Coordinates the agents across stages, handles errors cleanly, and builds the final report.
- **Database:** Stores tasks and execution results using SQLite with input validation and safe connection handling.
- **Streamlit Dashboard:** Provides an interface for submitting tasks, inspecting evidence review, and exporting reports (including JSON, text, and PDF).
- **Automated Tests:** Unit tests (`unittest`) covering the agents, database, LLM client, and orchestration workflow.

---

## Agent Workflow

The current workflow follows these stages:

1. The user submits a research task.
2. The Manager Agent validates the task and creates an execution plan.
3. The Researcher Agent gathers evidence and generates structured findings when an AI model is configured.
4. The Reviewer Agent checks structure, source quality, and preliminary evidence overlap.
5. The Analyst Agent synthesizes findings, gaps, and recommendations into an analytical report.
6. The Orchestrator combines the stage outputs and determines the final task status.
7. The SQLite database stores the task and its results.

---

## Project Structure

```text
ORBITX/
│
├── agent/
│   ├── analyst.py
│   ├── manager.py
│   ├── researcher.py
│   └── reviewer.py
│
├── backend/
│   ├── orchestrator.py
│   ├── database.py
│   ├── llm_client.py
│   └── search_service.py
│
├── data/
│   └── train_test_tasks.json
│
├── frontend/
│   ├── fonts/
│   │   └── Arabic.ttf
│   └── app.py
│
├── scripts/
│   ├── database_demo.py
│   ├── llm_client_demo.py
│   ├── manager_demo.py
│   └── orchestrator_demo.py
│
├── tests/
│   ├── test_agents.py
│   ├── test_database.py
│   ├── test_llm_client.py
│   ├── test_manager.py
│   └── test_orchestrator.py
│
├── main.py
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Technologies

- Python
- Streamlit
- SQLite
- Requests
- OpenAI-compatible Chat Completion API
- Unit Testing (`unittest`)

---

## Installation

1. Clone the repository:

```bash
git clone https://github.com/k6nji/ORBITX.git
cd ORBITX
```

2. Create a virtual environment:

```bash
python -m venv .venv
```

3. Activate the virtual environment (Windows PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```bash
pip install -r requirements.txt
```

---

## AI Model Configuration

ORBITX supports communication with an OpenAI-compatible Chat Completion API (such as Groq). Configure the following environment variables in a local `.env` file (do not commit `.env` or real API keys to Git):

| Variable | Description |
| :--- | :--- |
| `LLM_API_KEY` | API authentication key |
| `LLM_BASE_URL` | API base URL (for example, `https://api.groq.com/openai/v1`) |
| `LLM_MODEL` | Model identifier (for example, `openai/gpt-oss-120b`) |

AI-powered research requires a valid model configuration.

For cloud deployment on **Streamlit Community Cloud**, configure these same variables inside the app's **Secrets** settings using TOML format (`KEY = "value"`).

---

## Running the Application

1. Launch the Streamlit dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py
```

2. Or run the CLI entry point:

```powershell
.\.venv\Scripts\python.exe main.py
```

---

## Running Tests

Run the automated test suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Current Limitations

ORBITX is an evolving prototype with clear boundaries on verification:

- Text overlap and fetched page content do not constitute independent factual or live URL verification.
- RSS-only search results provide preliminary metadata rather than full article text and cannot receive full approval on their own.
- AI-powered research synthesis requires a configured compatible model.

---

## Future Development

Planned improvements include:

- Expanding multi-source retrieval and source credibility scoring.
- Improving agent collaboration and task coordination.
- Expanding specialized agents and report export formats.
- Supporting deeper research and innovation workflows.

---

## Project Status

- **Development Stage:** Prototype

ORBITX is under active development as a multi-agent research and innovation system.

Built by Team Kaivo.
