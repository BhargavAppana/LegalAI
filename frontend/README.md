# Cian Legal frontend

React + Vite application for your existing Legal AI v2 backend. Original cream/walnut editorial design, responsive layouts, local WebP artwork, and restrained CSS motion. No backend or database files are included.

## Windows / VS Code

1. Copy this `frontend` folder into your existing `legal-ai` repository, replacing the old starter frontend files (keep any personal changes backed up).
2. From your repository's `backend` folder, verify .env includes `LEGAL_DATA_DIR=corpus` if you are using the populated corpus from legal_data_v2. Set the actual Gemini and Hindsight settings as appropriate. Do not put API keys in frontend files. For testing without Hindsight set `HINDSIGHT_ENABLED=false`.
3. Start the backend in one terminal:
   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   python -m uvicorn main:app --reload
   ```
   Check http://127.0.0.1:8000/api/health (the uploaded corpus had 32 indexed documents).
4. In another terminal from repository root:
   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```
   Open http://localhost:5173. The Vite proxy automatically forwards /api to http://127.0.0.1:8000.
5. To make a production bundle: `npm run build`. For local bundle preview: `npm run preview`.

## API connection

For another API host, copy .env.example to .env and set VITE_API_BASE to its origin, e.g. https://api.example.com. Restart/rebuild after changes. Configure the backend FRONTEND_ORIGINS for your actual frontend origin. If using a same-origin production host, route /api/* to FastAPI; production Vite static files alone do not proxy requests. Do not expose this local backend publicly without access controls and private case isolation.

Optional LOCAL_API_TOKEN: if enabled on the backend, enter it in the Settings tab. It stays in browser sessionStorage, not a build-time variable. This is shared local API protection, not a real multi-user login system.

## Suggested test order

- Open Overview. Verify backend connected and indexed document count is 32 (or your current total).
- Search "bail" in Legal research using Search passages only. No model key is needed for keyword retrieval.
- Make a case file, select it in Research, and save a source.
- Generate research brief after configuring Gemini. Open linked case and start a mock hearing.
- Submit an argument, search and select evidence, finish and inspect Practice analytics.
- Check legal library, import a PDF, add exhibits/notes, export research/case, and use stress test.
- Historical replay selection depends on curated replay records in the backend; create them via /docs if none exist. The UI does not administer replays.
- Missing PDF files show an error rather than pretending they exist. Catalogue-only entries are not searchable passages.

## Verification

Production Vite build and a Chromium browser integration check were run against a temporary copy of the supplied database, with model calls mocked for research, argument and scoring. The actual search, case file, bookmark, trial and report persistence and analytics APIs ran on FastAPI. Live Gemini/Hindsight credentials, all alternate paths, and production deployment have not been verified. Do not use generated legal findings as authoritative legal advice. The frontend does not change your Python backend or DB.

## Source layout

- src/main.jsx: pages, navigation and API helpers
- src/style.css: design system, responsiveness and CSS motion (respects reduced-motion)
- public/hero.webp: original generated architecture image
- vite.config.js: local API proxy
