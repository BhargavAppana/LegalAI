# Legal AI — backend MVP

Python 3.11+ recommended. Local single-user research prototype, **not ready for a public deployment**.
Uses SQLite FTS5 keyword retrieval, PyMuPDF page-aware indexing, Gemini or Ollama, and Hindsight feedback memory.
No judgments included; start by downloading authentic public documents and uploading them. No automatic legal-validity checking.

## Windows setup
Extract the ZIP contents into your existing `legal-ai/backend` folder. Keep your existing .venv.
In PowerShell, inside backend:

    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    Copy-Item .env.example .env
    notepad .env

Do not overwrite an existing .env. Set HINDSIGHT_API_KEY (cloud) and GEMINI_API_KEY. Obtain keys from your provider dashboards.
For self-hosted Hindsight set HINDSIGHT_BASE_URL=http://localhost:8888. For Ollama set LLM_PROVIDER=ollama and the installed model.
Choose an available GEMINI_MODEL for your account, if the default is unavailable.
Hindsight banks are domain-specific in the local workspace. If the service requires pre-creating banks, create the IDs
local-demo-india-criminal and local-demo-india-family (or change the workspace prefix).
Run:

    python -m uvicorn main:app --reload

Open http://127.0.0.1:8000/docs.

## First demo
1. Download a real judgment from https://registry.opendata.aws/indian-supreme-court-judgments/ or a statute from https://www.indiacode.nic.in/.
2. Swagger POST /api/upload: PDF, real title, domain criminal/family, kind judgment/statute. Supply official source URL, citation, year and court when known. Scanned PDFs need OCR first.
3. GET /api/search?q=bail&domain=criminal (replace query with words from your document).
4. POST /api/research with {"question":"Find rulings relevant to bail","domain":"criminal"}.
5. POST /api/feedback with {"correction":"Prefer Supreme Court and page-specific citations","domain":"criminal"}.
6. GET /api/memory?q=research preferences&domain=criminal; repeat a research query and inspect memories and memory_status.
7. GET /api/history for past briefs.

PDF viewer: resolve returned pdf_url relative to the API base (http://127.0.0.1:8000). Citation fragment #page=N opens the physical PDF page, not necessarily printed page numbering.
For local CLI bulk import, call python -m scripts.import_pdf for each PDF.
For genuine corpus use, preserve dataset attribution: https://registry.opendata.aws/indian-supreme-court-judgments/ and original source URLs.

## Tests
Run python -m unittest discover -s tests -v.
Tests use synthetic PDFs and mock the external LLM and retain operation.

## Limits and data protection
This is a single-user local MVP; no authentication, access control, semantic retrieval, OCR or automatic corpus download.
Only retrieved chunk IDs are accepted as citations, but this does not prove that claims are supported or cases are still valid.
The system sends research queries, feedback and retrieved content to configured services. Use public documents and synthetic,
non-confidential queries only until access control, consent, provider data policies, retention, and confidentiality safeguards are handled.
Lawyer feedback is not legal authority. Verify original judgments, statutory versions and subsequent treatment.
Do not expose the server publicly without auth, per-user bank/access isolation, safe storage, request limits and production configuration.
