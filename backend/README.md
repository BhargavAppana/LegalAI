# LexArena / Legal AI v2 — FastAPI backend

A local, single-user hackathon prototype for Indian criminal and family law. The original V1 database and endpoints are preserved; new workspace, trial, report, catalogue and embedding tables are added on startup. This is a new backend package, not a modification of your local Git repository.

## Windows setup

1. In your repository, commit and preserve the old branch. Switch to `legal_ai_v2`. Back up `backend/data` and `backend/.env` separately (Git ignores them).
2. Extract this ZIP **inside your existing backend folder**. Overwrite matching source files on the new branch, not your .venv, .env or data folder. The ZIP does not contain those.
3. PowerShell, inside backend:

    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt

   If the virtual environment is missing: `py -m venv .venv`, then activate it.
4. If no .env exists: `Copy-Item .env.example .env`. Otherwise add missing variables from .env.example manually (keep keys). Open `notepad .env`.

   Required for hosted operation:
   - HINDSIGHT_BASE_URL=https://api.hindsight.ai
   - HINDSIGHT_API_KEY=... (omit key for a local instance that requires none)
   - HINDSIGHT_ENABLED=true
   - HINDSIGHT_WORKSPACE=choose-a-unique-workspace-prefix
   - LLM_PROVIDER=langchain (LangChain Gemini adapter; use gemini for direct SDK, ollama for local Qwen)
   - GEMINI_API_KEY=... (not needed for Ollama)
   - GEMINI_MODEL=gemini-3.8-flash (choose a valid model available to your API account)

   Create memory banks in the console if necessary: <prefix>-india-criminal and <prefix>-india-family.
   For Ollama, set OLLAMA_URL and OLLAMA_MODEL. For isolated offline retrieval testing, disable Hindsight.
5. Start: `python -m uvicorn main:app --reload`
6. Swagger: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/api/health

The default is loopback-only. A LOCAL_API_TOKEN enables a shared bearer-token gate (Swagger Authorize). It is NOT multi-user authentication. Do not publicly expose the backend without real identity, per-user authorization, quotas, secure file access and privacy controls. A static token in a public React bundle is not safe.

## Demo: Research → My Cases → Mock Trial → Feedback

All example facts are fictional. Import authoritative public PDF documents first; no judgments are bundled.

### 1. Legal research
POST /api/upload (multipart): file, title, domain criminal/family, kind judgment/statute, optional year, court, citation, source_url.
GET /api/search?q=bail&domain=criminal.
POST /api/workspaces:
    {"title":"Demo bail hearing","domain":"criminal","facts":"Fictional case facts for advocacy practice"}
Copy response id (WORKSPACE_ID).

POST /api/research:
    {"question":"Find decisions relevant to bail","domain":"criminal","workspace_id":"WORKSPACE_ID"}
Findings include supporting/contrary/neutral stance, source chunk IDs, exact indexed passages and physical PDF page links. No matching evidence means no fabricated answer. Source ID validation is not a legal entailment/citator check.

In My Cases: GET /api/workspaces/WORKSPACE_ID. Save a judgment via POST /api/workspaces/WORKSPACE_ID/bookmarks:
    {"document_id":"DOCUMENT_ID","note":"Review"}
Add notes with POST /api/workspaces/WORKSPACE_ID/notes:
    {"text":"Research question to revisit"}
Private case evidence via POST /api/workspaces/WORKSPACE_ID/exhibits (multipart title, file). These extracted case records are separate from global public legal retrieval. Add previously completed research using POST /api/workspaces/WORKSPACE_ID/research with research_id. Download Markdown or PDF brief: GET /api/research/RESEARCH_ID/export or /pdf. Markdown preserves Unicode, PDF is a basic Latin-font printout, not a court filing.

### 2. Mock trial
POST /api/trial/start:
    {"mode":"research","workspace_id":"WORKSPACE_ID","side":"applicant","max_rounds":5}
Copy response id (TRIAL_ID). Returned resources include saved bookmarks, notes, research IDs, and source chunk IDs. Linked research is snapshotted at start. User opens saved material or runs live search:
GET /api/trial/TRIAL_ID/search?q=bail

POST /api/trial/argue:
    {"trial_id":"TRIAL_ID","text":"My argument based on the case record","chunk_ids":[123]}
Use actual chunk IDs from your own retrieval, or omit chunk_ids. Opponent independently retrieves cases; judge sees selected plus independently retrieved evidence. Each argument calls opposing counsel then judge. You may also call /api/trial/objection with the same shape. To practise witnesses, start a trial with witness_statement (fictional fixed text) then POST /api/trial/witness. All user turns count toward max_rounds.

POST /api/trial/finish:
    {"trial_id":"TRIAL_ID","retain_feedback":true}
Report has five rubric scores, strengths, improvements and new research questions. With explicit retain_feedback, numerical practice scores and weakest rubric areas go to Hindsight (not the complete transcript or case facts). Later non-replay trials recall practice focus. Reports and transcript persist in SQLite. GET /api/trial/analytics shows performance trends.
GET /api/trial/report?trial_id=TRIAL_ID; GET /api/trial/history; GET /api/trial/TRIAL_ID.

### 3. Stress test
POST /api/workspaces/WORKSPACE_ID/stress-test:
    {"text":"Proposed argument to challenge"}
Returns graph nodes (claims and source passages), edges and suggested research questions, saved in workspace. Unavailable citation IDs cannot become supporting nodes. Graph visualization belongs to the frontend.

### 4. Custom and historical modes
POST /api/trial/start with mode=custom, domain, facts, side, max_rounds.
For historical replay, manually curate outcome-free facts and issues from a real indexed judgment with known decision year. POST /api/trial/replays with title, domain, facts, issues, judgment_id. Then POST /api/trial/start with mode=replay and replay_id. It excludes the withheld decision and same/later-year or undated authorities from trial search, rejects selected forbidden passages, and hides prior memories. The original judgment and optional comparison appear after finishing. General research remains available outside the trial; the model may already know a historical case from pretraining, so this is not a proctored exam or guaranteed blind test.

## Data ingestion

Official public data sources:
- https://registry.opendata.aws/indian-supreme-court-judgments/ (CC BY 4.0; attribute source)
- https://www.indiacode.nic.in/ (statute texts; preserve version/date)
- https://registry.opendata.aws/indian-high-court-judgments/ (future bulk expansion)

Manual CLI:
    python -m scripts.import_pdf "C:\path\case.pdf" --title "Actual case title" --domain criminal --year 2023 --court "Supreme Court of India"

Optional public Supreme Court metadata importer:
    pip install -r requirements-data.txt
    python -m scripts.import_aws --year 2023

Browse /api/catalogue?q=...; this metadata is **not** full-text evidence. After selecting a genuine case and manually confirming its domain, download and index by returned catalogue ID:
    python -m scripts.import_aws --year 2023 --index-id ACTUAL_ID --domain criminal
Repeat --index-id to ingest several. This calls public S3; no AWS key required. Dataset path conventions may change, so validate metadata/PDF matches. No automatic domain classification or automatic full-corpus download.
Scanned PDFs require OCR beforehand. Only public judgments/statutes should be uploaded to /api/upload.

## Optional semantic search
    pip install -r requirements-semantic.txt
    python -m scripts.build_embeddings
Set SEMANTIC_ENABLED=true in .env and restart. It uses a local SentenceTransformer model and SQLite-stored normalized vectors, ranking by cosine similarity and fusing with FTS5 ranks. Default is keyword-only so the MVP can run without model downloads. Re-run after new documents or changing model. The model needs a one-time download; corpus-wide vector scanning is appropriate for a small MVP, not millions of judgments. On semantic error search falls back to keywords.

## Testing and verification
    python -m unittest discover -s tests -v
    python -m compileall -q .

Tests cover synthetic PDF ingestion, original source/page retrieval, domain isolation, workspace linkage and exhibits, research export, invalid citation handling, stress graph, trial round state, opponent/judge/witness/objection, report generation, Hindsight retain/recall flow with mocks, replay restrictions, model failure rollback, auth gate, OpenAPI routes and hybrid result filtering. No external API credentials used; live model/Hindsight/S3 and actual embedding model downloads must be validated on your machine.

## Design and limitations
The Gemini LangChain adapter handles model calls; the trial engine uses explicit, bounded Python orchestration (role-specific LLM calls) rather than unrestricted autonomous agents. The existing direct Gemini and Ollama options still work. Hindsight memory is distinct from legal authority. Legal claims must be verified by a lawyer against original current law and subsequent case treatment. No live case outcome probability. No production citator, real-time speech, 3D courtroom, multiuser access, full-corpus integration or automated legal advice. Treat all case prompts/feedback as untrusted inputs. Provider prompts can include public source passages and case facts; use only non-confidential examples until privacy, retention and security policies are reviewed. Never commit .env or data.
