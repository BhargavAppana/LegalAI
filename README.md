# CianLegal.ai

**Research with evidence. Practise with purpose. Improve with experience.**

CianLegal.ai connects source-grounded legal research with interactive courtroom simulations for Indian criminal and family law. Researchers and law students can discover relevant judgments, organize evidence in case workspaces, argue before simulated courtroom participants, and receive structured feedback on their advocacy.

Its distinguishing feature is a continuous feedback loop powered by **Hindsight**: previous practice feedback can inform the challenges presented in subsequent hearings.

```mermaid
flowchart LR
    A[Legal research] --> B[Case workspace]
    B --> C[Mock courtroom]
    C --> D[Advocacy report]
    D -->|Opt-in rubric memory| E[Hindsight]
    E -->|Recall practice focus| C
    D -->|New research questions| A
```

## Features

| Module | What it does |
| --- | --- |
| Legal Research | Search indexed judgments and statutes, generate source-linked briefs, inspect retrieved passages, and export research as Markdown or PDF. |
| Legal Library | Browse criminal and family law collections, search case metadata, download original judgments, and import searchable PDFs. |
| Case Workspaces | Organize case facts, bookmarked authorities, private notes, research history and exhibits in a single workspace. |
| Mock Courtroom | Practise arguments, objections and witness questioning against simulated judges and opposing counsel. |
| Argument Stress Testing | Identify weak assumptions, missing evidence and contrary interpretations, with links to retrieved source passages. |
| Advocacy Reports | Evaluate reasoning, citation usage, evidence usage, rebuttal and clarity through a structured scoring rubric. |
| Practice Analytics | Review completed hearings, individual scores and progress across legal domains. |
| Hindsight Memory | Retain opted-in practice feedback, recall coaching preferences, and reflect on research feedback. |

### Three ways to practise

- **Custom case:** Enter fictional case facts, choose a legal domain and side, and start a hearing.
- **From case file:** Import the facts, linked research, bookmarks and exhibits from an existing workspace.
- **Blind historical replay:** Work through a curated historical scenario with outcome-free facts. The linked decision is withheld from trial retrieval and revealed after completion, together with a comparison when available.

## How Hindsight is used

[Hindsight](https://github.com/vectorize-io/hindsight) provides the application’s long-term AI memory layer. It plays a different role from the language model and the legal database.

- **Retain:** When feedback retention is enabled at the end of a hearing, the backend sends the five numerical advocacy scores and the two weakest rubric areas to Hindsight.
- **Recall:** When a new non-replay hearing begins, the engine retrieves practice preferences and makes them available to the opposing counsel.
- **Reflect:** Legal research includes memory recall and reflection tools, alongside the ability to retain researcher corrections.

For example, a learner with low citation and rebuttal scores can receive more targeted challenges in a subsequent hearing. The language model receives recalled preferences as context; its weights are not retrained.

The backend separates memory banks by workspace namespace and legal domain, using identifiers such as `local-demo-india-criminal` and `local-demo-india-family`. Rubric retention sends scores and practice focus, rather than the complete transcript or case facts. Memories are not treated as authoritative legal evidence.

Learn more: [Hindsight documentation](https://hindsight.vectorize.io/) · [Hindsight source code](https://github.com/vectorize-io/hindsight) · [Agent memory concepts](https://vectorize.io/what-is-agent-memory).

## Architecture

```mermaid
flowchart TB
    UI["React + Vite frontend"] <-->|REST API| API["FastAPI"]
    API --> W["Case workspaces / trial engine"]
    API --> R["Legal research / retrieval"]
    W --> R
    W --> L["LangChain + Gemini"]
    R --> L
    W --> M["Hindsight memory"]
    R --> M
    W <--> DB[("SQLite")]
    R <--> DB
    R --> P["Original PDFs"]
```

### Retrieval and orchestration

- **Document ingestion:** PyMuPDF extracts page-aware text from PDF documents; chunks are stored with their original document and page identifiers. SHA-256 hashes support duplicate detection within each domain.
- **Retrieval:** SQLite FTS5 provides keyword search; optional SentenceTransformer embeddings support hybrid ranking.
- **Research:** The model returns structured findings and source chunk IDs. The backend validates that cited IDs exist in the supplied evidence before returning findings.
- **Courtroom:** Explicit Python orchestration retrieves relevant authorities and invokes role-specific model prompts. An argument normally produces an opposing counsel response followed by a judge response. Objections and witness questions use their respective roles.
- **Persistence:** Case materials, research, trial transcripts, rubric reports and analytics are stored in SQLite. Hindsight supplies recalled coaching context separately.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, Vite, CSS animations |
| Backend | Python, FastAPI, Uvicorn, Pydantic |
| LLM orchestration | LangChain, Google Gemini |
| Alternative model providers | Direct Gemini SDK, Ollama |
| Persistent storage | SQLite, FTS5 |
| Document processing | PyMuPDF |
| AI memory | Hindsight |
| Optional semantic search | SentenceTransformers |

## Repository structure

```text
legal-ai/
├── backend/
│   ├── main.py                 # FastAPI application and research endpoints
│   ├── config.py               # Environment and data settings
│   ├── database.py             # Schema and persistence
│   ├── routers/
│   │   ├── workspaces.py       # Case files, exhibits and notes
│   │   ├── trials.py           # Hearings, reports and analytics
│   │   └── catalogue.py        # Legal catalogue
│   ├── services/
│   │   ├── ingestion.py        # PDF extraction and indexing
│   │   ├── retrieval.py        # Source retrieval
│   │   ├── research.py         # Source-grounded research
│   │   ├── trial_engine.py     # Courtroom orchestration
│   │   ├── stress.py           # Argument stress testing
│   │   ├── memory.py           # Hindsight integration
│   │   ├── llm.py              # Model adapters
│   │   └── semantic.py         # Optional vector retrieval
│   ├── scripts/               # Corpus import and embedding utilities
│   ├── tests/                 # Backend tests
│   ├── corpus/                # Local legal database and original PDFs
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── main.jsx
│   │   └── style.css
│   ├── vite.config.js
│   ├── package.json
│   └── package-lock.json
└── README.md
```

## Getting started

### Prerequisites

- Python 3.11 or 3.12 recommended
- Node.js 20+ and npm
- Gemini API key, or a configured local Ollama instance
- Hindsight instance and credentials for memory-enabled operation

Clone the repository using its GitHub clone URL, then open the repository root in your terminal.

### 1. Install the backend

Windows PowerShell:

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

On Linux or macOS, use `python3 -m venv .venv` and `source .venv/bin/activate` to create and activate the environment, and `cp .env.example .env` to create the configuration file. If you already have a `.env`, preserve it and edit the necessary values instead of overwriting it.

### 2. Configure environment variables

Edit `backend/.env`:

```dotenv
LEGAL_DATA_DIR=corpus

LLM_PROVIDER=langchain
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.8-flash

HINDSIGHT_ENABLED=true
HINDSIGHT_BASE_URL=https://api.hindsight.ai
HINDSIGHT_API_KEY=your_hindsight_api_key
HINDSIGHT_WORKSPACE=cianlegal-local

SEMANTIC_ENABLED=false
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
LOCAL_API_TOKEN=
```

Use a Gemini model available to your API account and the base URL and credentials supplied by your Hindsight instance. If your instance requires pre-created memory banks, use `cianlegal-local-india-criminal` and `cianlegal-local-india-family` for the example workspace. Set `HINDSIGHT_ENABLED=false` to run without remote memory.

To use Ollama instead, set `LLM_PROVIDER=ollama`, `OLLAMA_URL=http://localhost:11434` and `OLLAMA_MODEL=qwen3:4b` after making that model available locally.

### 3. Prepare the corpus

The backend initializes its SQLite schema on startup. Place an existing indexed corpus and its matching original PDFs in:

```text
backend/corpus/
├── legal.db
└── pdfs/
    └── <document-id>.pdf
```

Run the backend from the `backend` directory when using the relative `LEGAL_DATA_DIR=corpus` setting. The application uses the filenames recorded in SQLite to serve PDF downloads.

Alternatively, import public legal documents through Legal Library → Import PDF or from the backend directory:

```bash
python -m scripts.import_pdf path/to/judgment.pdf --title "Case title" --domain criminal --kind judgment --year 2023
```

Catalogue metadata can be imported separately:

```bash
python -m pip install -r requirements-data.txt
python -m scripts.import_aws --year 2023
```

The metadata catalogue is distinct from indexed full-text evidence. Select and verify actual public documents before indexing them.

### 4. Run the backend

```bash
python -m uvicorn main:app --reload
```

- Backend: <http://127.0.0.1:8000>
- API documentation: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/health>

### 5. Run the frontend

In a second terminal from the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The Vite development proxy forwards `/api` requests to the local FastAPI server.

To build the frontend:

```bash
npm run build
```

For optional remote API configuration, see `frontend/.env.example`.

## Example workflow

1. Open Legal Research and select Criminal law or Family law.
2. Search for relevant source passages and generate a research brief.
3. Create a case file; link the research, bookmark judgments, add notes and upload fictional exhibits.
4. Use the case's **Practice this case** action to enter a mock courtroom.
5. Submit arguments, raise objections, question a fictional witness and cite passages through the Evidence desk.
6. Finish the hearing to receive an advocacy report.
7. Opt in to Hindsight rubric retention and revisit the recommended research questions in future practice.
8. Review progress in Practice Analytics.

## API overview

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Connection and indexed-document count |
| GET | `/api/search` | Search legal passages |
| POST | `/api/research` | Generate a source-linked brief |
| GET | `/api/cases` | Browse indexed judgments |
| GET | `/api/statutes` | Browse indexed statutes |
| GET | `/api/catalogue` | Browse catalogue metadata |
| POST | `/api/upload` | Index a public legal PDF |
| POST | `/api/workspaces` | Create a case workspace |
| POST | `/api/workspaces/{id}/stress-test` | Challenge an argument |
| POST | `/api/trial/start` | Start a hearing |
| POST | `/api/trial/argue` | Submit an argument |
| POST | `/api/trial/objection` | Raise an objection |
| POST | `/api/trial/witness` | Question a fictional witness |
| POST | `/api/trial/finish` | Generate a report and optionally retain feedback |
| GET | `/api/trial/analytics` | Retrieve practice scores |
| GET | `/api/memory` | Recall research memory |
| POST | `/api/memory/reflect` | Reflect on research memory |

Full request and response schemas are available through the interactive FastAPI documentation.

## Testing and development

Run backend tests from the `backend` folder:

```bash
python -m unittest discover -s tests -v
```

The tests cover synthetic document ingestion, domain separation, source validation, workspace linkage, exports, courtroom orchestration, reports and memory integration using mocked external model calls.

For manual integration testing, use fictional case facts and exhibits to exercise the complete research-to-trial workflow. Verify live provider requests, report persistence and Hindsight retention with your configured credentials. Keep keys, private case records, runtime databases and dependency folders out of public commits.

## Dataset sources

- [Indian Supreme Court Judgments — AWS Open Data Registry](https://registry.opendata.aws/indian-supreme-court-judgments/)
- [India Code — official legislation portal](https://www.indiacode.nic.in/)

Preserve source attribution and applicable dataset terms when distributing corpus materials. Use the application for educational research and advocacy practice; verify legal findings against original current authorities. It is not a substitute for professional legal advice.

---

**CianLegal.ai — a continuous cycle of research, preparation, advocacy and reflection.**
