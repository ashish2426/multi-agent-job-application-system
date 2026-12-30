# Multi-Agent Job Application System

A production-structured, human-in-the-loop multi-agent job application assistant built with **Python 3.11**, **LangGraph**, **LangChain**, **OpenAI API**, **Streamlit**, **SQLite**, **Pydantic**, and **pytest**.

> **Safety & Privacy Notice:**
> - Automatic job application submission is **strictly disabled**. The system prepares research, match scoring, tailored drafts, and verification audits for **manual human review**.
> - Candidate PII (SSN, email, phone number, street address) can be automatically masked before LLM calls (`MASK_PII_FOR_LLM=true`).

---

## Interface Preview

Visual walkthrough of the **AetherApply 3D Studio** across all four stages of the workflow:

| 1. 3D Studio & Application Workspace | 2. Compatibility Match & Research Sources |
| :---: | :---: |
| ![3D Studio & Application Workspace](docs/images/01-studio-3d-workspace.png) | ![Compatibility Match & Research Sources](docs/images/02-compatibility-match-and-sources.png) |

| 3. Tailored Drafts & Claim Verification | 4. Application Pipeline Tracker |
| :---: | :---: |
| ![Tailored Drafts & Claim Verification](docs/images/03-tailored-drafts-and-verification.png) | ![Application Pipeline Tracker](docs/images/04-application-pipeline-tracker.png) |

---

## Architecture

The workflow is orchestrated as a **LangGraph `StateGraph`** sharing a typed `AgentState`:

```text
START
  │
  ▼
[prepare_privacy] ──(PII redaction on resume text)
  │
  ▼
[research_agent]  ──(Search API / URL fetch / JD parsing + SourceCitations)
  │
  ▼
[matcher_agent]   ──(Explainable compatibility score + skill evidence)
  │
  ▼
[writer_agent]    ──(Cover letter + recruiter outreach + LinkedIn note)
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

1. **Research Agent** (`src/agents/research_agent.py`): Researches the company, role summary, required/preferred skills, responsibilities, and application details using a configured search API (**Tavily** or **Serper**), optional direct job URL inspection, and user-provided job descriptions, producing traceable `SourceCitation` records.
2. **Matcher Agent** (`src/agents/matcher_agent.py`): Compares the candidate's skills, experience, and resume text against researched requirements to produce an explainable weighted compatibility score (`55%` Required Skills, `15%` Preferred Skills, `15%` Experience Alignment, `15%` Domain Keyword Overlap) plus skill-by-skill evidence excerpts.
3. **Writer Agent** (`src/agents/writer_agent.py`): Drafts a personalized cover letter, recruiter outreach email, LinkedIn connection note, and key talking points grounded strictly in verified candidate evidence. Supports revision loops when the Validator flags unsupported claims.
4. **Validator Agent** (`src/agents/validator_agent.py`): Audits generated drafts against the candidate's resume/profile, checks that research citations are present and valid, scans for accidental PII leakage, and outputs a confidence score and pass/review verdict.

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
├── pyproject.toml                  # Project & pytest configuration
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variable template
├── .gitignore
├── docs/images/                    # Interface preview screenshots
├── data/                           # Local SQLite database storage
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
└── tests/                          # pytest unit & integration test suite
```

---

## Setup & Configuration

### 1. Virtual Environment & Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Environment Variables (Optional for Live Mode)

Copy `.env.example` to `.env` and add your keys if you want live LLM synthesis and live web search:

- `OPENAI_API_KEY`: Enables live LLM-powered agent synthesis via `langchain-openai` (`gpt-4o-mini` by default).
- `TAVILY_API_KEY` *(recommended)* or `SERPER_API_KEY`: Enables live web research and source citations.

> **Mock Mode:** If API keys are omitted (or `USE_MOCK_MODE=true`), the system automatically runs in deterministic **Mock Mode** so all workflows, scoring, validation, PDF parsing, and SQLite tracking work out-of-the-box without external credentials.

---

## Running the Application

Start the **3D Web Studio** (recommended):

```powershell
.\.venv\Scripts\python.exe -m uvicorn web_server:app --host 127.0.0.1 --port 8502
```

Then open **http://127.0.0.1:8502** in your browser.

Or start the classic **Streamlit interface**:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

---

## Running Tests

Run the full unit and integration test suite with `pytest`:

```powershell
.\.venv\Scripts\python.exe -m pytest
```
