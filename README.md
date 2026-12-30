# Multi-Agent Job Application System (AetherApply 3D Studio)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-6366F1)
![OpenAI](https://img.shields.io/badge/LLM-LangChain%20%2B%20OpenAI-10A37F)
![Frontend](https://img.shields.io/badge/Frontend-3D%20Web%20Studio%20%2B%20Streamlit-06B6D4)
![Database](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-24%20Passed%20(pytest)-10B981)
![License](https://img.shields.io/badge/License-MIT-F97316)

A production-structured, human-in-the-loop **Multi-Agent Job Application Assistant** built with **Python 3.11**, **LangGraph**, **LangChain**, **OpenAI API**, **Tavily Search API**, **Starlette**, **Streamlit**, **SQLite**, **Pydantic v2**, and **pytest**.

> **Safety & Privacy Policy**
> - **No Automatic Submission:** Automatic job application submission is strictly disabled. Every cover letter, outreach message, and research report is prepared for **manual human review**.
> - **PII Protection:** Sensitive personal identifiers (SSN, email, phone number, street address) are automatically masked before external AI calls (`MASK_PII_FOR_LLM=true`).

---

## Interface Preview

Visual walkthrough of the **AetherApply 3D Studio**:

### Full Studio Overview & Live Agent Pipeline
![AetherApply 3D Studio Overview](docs/images/aetherapply-studio-overview.png)

| Interactive 3D Multi-Agent Constellation | Candidate Resume & Target Role Workspace |
| :---: | :---: |
| ![Interactive 3D Multi-Agent Constellation](docs/images/3d-agent-constellation.png) | ![Candidate Resume & Target Role Workspace](docs/images/candidate-and-role-workspace.png) |

---

## Key Features

- **4-Agent LangGraph Orchestration:** Coordinates Research, Matching, Writing, and Validation agents with conditional error-halting and automatic revision loops when unsupported claims are detected.
- **Live Web Research & Citations:** Integrates **Tavily Search API** (or **Serper API**) plus direct job URL extraction to compile traceable `SourceCitation` records, with deterministic Mock Mode fallback when offline.
- **Explainable Compatibility Scoring:** Transparently breaks down candidate-role fit (`55%` Required Skills, `15%` Preferred Skills, `15%` Experience Alignment, `15%` Domain Keyword Overlap) with exact resume evidence excerpts.
- **Fact & Source Verification:** Audits generated cover letters, recruiter emails, and LinkedIn notes against candidate resume evidence to prevent hallucinated skills or inflated experience.
- **PDF/TXT/MD Resume Upload & SQLite Tracking:** Extracts text and skills locally via `pypdf` and tracks application lifecycles (`Drafted`, `Validated`, `Needs Review`, `Ready to Apply`, `Applied (Manual)`, `Interviewing`, `Archived`) in SQLite.
- **Dual Frontend Options:** Includes both the custom interactive **3D Web Studio** (`web_server.py` + `frontend/`) and a **Streamlit** UI (`app.py`).

---

## Tools & Tech Stack

| Layer | Technologies Used |
| :--- | :--- |
| **AI & Multi-Agent Orchestration** | LangGraph, LangChain, LangChain-OpenAI, OpenAI API (`gpt-4o-mini`) |
| **Live Web Research & Parsing** | Tavily Search API (`tavily-python`), Serper API, `httpx`, `BeautifulSoup4`, `pypdf` |
| **Backend & Validation** | Python 3.11, Starlette, Uvicorn, Pydantic v2, Pydantic Settings, `python-dotenv` |
| **Database** | SQLite (`sqlite3` with foreign-key enforcement & JSON model serialization) |
| **Frontend** | Custom 3D HTML5 Canvas / CSS3 / Vanilla JS Studio (`frontend/`) + Streamlit (`app.py`) |
| **Testing & Quality** | `pytest`, Starlette `TestClient`, Streamlit `AppTest` |

---

## Architecture

The workflow runs as a **LangGraph `StateGraph`** sharing a typed `AgentState`:

```text
START
  │
  ▼
[prepare_privacy] ──(Masks SSN, email, phone, and address in resume text)
  │
  ▼
[research_agent]  ──(Tavily/Serper search + URL fetch + JD parsing + SourceCitations)
  │
  ▼
[matcher_agent]   ──(Explainable compatibility score + skill-level resume evidence)
  │
  ▼
[writer_agent]    ──(Cover letter + recruiter outreach email + LinkedIn note)
  │
  ▼
[validator_agent] ──(Claim verification + citation audit + PII leak check)
  │
  ├──(if unsupported claims & revision_count < max_revisions)──► [writer_agent]
  │
  ▼
 END ──► Persisted to SQLite (candidates, jobs, applications)
```

### The Four AI Agents

1. **Research Agent** (`src/agents/research_agent.py`): Gathers company overview, role summary, required/preferred skills, responsibilities, and application details with `SourceCitation` provenance.
2. **Matcher Agent** (`src/agents/matcher_agent.py`): Compares candidate skills, inferred/stated years of experience, and resume text against researched requirements to generate an explainable score breakdown.
3. **Writer Agent** (`src/agents/writer_agent.py`): Drafts personalized cover letters, recruiter outreach emails, LinkedIn connection notes, and talking points grounded strictly in verified candidate evidence.
4. **Validator Agent** (`src/agents/validator_agent.py`): Verifies every skill and experience claim against the candidate's resume, checks citation validity, scans for PII leakage, and outputs a confidence score.

---

## Project Structure

```text
multi-agent-job-application-system/
├── web_server.py                   # Starlette/Uvicorn ASGI server for the 3D Web Studio
├── frontend/                       # Custom 3D Web Studio UI (HTML5 Canvas, CSS3, JS)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── app.py                          # Classic Streamlit frontend (4 tabs)
├── .streamlit/config.toml          # Streamlit theme configuration
├── docs/images/                    # Interface preview screenshots
├── data/                           # Local SQLite database directory (.gitkeep)
├── src/
│   ├── config/settings.py          # Pydantic Settings (Live vs Mock mode)
│   ├── models/schemas.py           # Pydantic v2 domain schemas
│   ├── models/state.py             # LangGraph AgentState
│   ├── agents/
│   │   ├── base.py                 # LangChain ChatOpenAI structured wrapper
│   │   ├── skill_catalog.py        # Canonical skill extraction & alias matching
│   │   ├── research_agent.py       # Research Agent
│   │   ├── matcher_agent.py        # Matcher Agent
│   │   ├── writer_agent.py         # Writer Agent
│   │   └── validator_agent.py      # Validator Agent
│   ├── graph/workflow.py           # LangGraph StateGraph orchestration
│   ├── database/repository.py      # SQLite persistence & status tracking
│   ├── services/pipeline_service.py# UI-to-backend orchestration service
│   ├── ui/                         # Streamlit 3D & animated helper components
│   │   ├── components.py
│   │   └── styles.py
│   └── utils/
│       ├── pdf_parser.py           # PDF/TXT/MD resume extraction (pypdf)
│       ├── privacy.py              # PII detection & redaction
│       └── search_client.py        # Tavily / Serper / URL / Mock search client
├── tests/                          # pytest unit & integration test suite
├── pyproject.toml                  # Project metadata & pytest configuration
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variable template
├── .gitignore
├── LICENSE                         # MIT License
└── README.md
```

---

## Setup & Configuration

### 1. Clone & Create Virtual Environment

```powershell
git clone https://github.com/ashish2426/multi-agent-job-application-system.git
cd multi-agent-job-application-system
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment Variables (Optional for Live Mode)

Copy `.env.example` to `.env` and add your credentials if you want live LLM generation and live web search:

- `OPENAI_API_KEY`: Enables live LLM synthesis via `langchain-openai` (`gpt-4o-mini` by default).
- `TAVILY_API_KEY` *(recommended)* or `SERPER_API_KEY`: Enables live web research and source citations.

> **Mock Mode:** When API keys are omitted (or `USE_MOCK_MODE=true`), the application automatically runs in deterministic **Mock Mode**, allowing full offline testing of workflows, scoring, validation, PDF parsing, and SQLite tracking.

---

## Running the Application

Start the **3D Web Studio** (recommended):

```powershell
.\.venv\Scripts\python.exe -m uvicorn web_server:app --host 127.0.0.1 --port 8502
```

Then open **http://127.0.0.1:8502** in your browser.

Or start the **Streamlit interface**:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

---

## Running Tests

Execute the full unit and integration test suite with `pytest`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

---

## Author

**Ashish Kumar**  
*B.Tech in Computer Science Engineering (2024–2027), SKTIM (Maharishi Dayanand University) | Diploma in Computer Science (2024), DSEU*

- **Focus Areas:** Python Development, Full-Stack Web Applications, Database Management, Multi-Agent AI Systems
- **Experience & Training:** Python Programming Intern at **CodSoft** | Communication & IT Trainee at **Tech Mahindra Foundation**
- **Technical Skills:** Python, C, C++, Java, HTML, CSS, SQL, Git & GitHub, VS Code
- **GitHub:** [github.com/ashish2426](https://github.com/ashish2426)
- **LinkedIn:** [linkedin.com/in/ashish-kumar-ba6883233](https://www.linkedin.com/in/ashish-kumar-ba6883233)

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
