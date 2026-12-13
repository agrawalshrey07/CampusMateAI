# CampusMate AI

An AI-powered college information chatbot that fetches publicly available college notices, reads attached PDFs, filters notices by date, and generates concise summaries using the Google Gemini API.

> **Status:** Initial project scaffold — core folder structure, configuration, health checks, and modern UI shell are in place. Notice scraping, PDF extraction, and live Gemini inference are stubbed for upcoming milestones.

---

## Project Structure

```text
CampusMateAI/
├── .env.example                 # Template for API keys and environment settings
├── .gitignore                   # Git ignore rules for Python, Node, and secrets
├── README.md                    # Project overview and local setup guide
├── backend/                     # Python FastAPI service
│   ├── requirements.txt         # Backend Python dependencies
│   ├── app/
│   │   ├── main.py              # FastAPI app entrypoint & CORS configuration
│   │   ├── core/
│   │   │   └── config.py        # Pydantic Settings (loads env vars safely)
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py    # Versioned API router
│   │   │       └── endpoints/
│   │   │           ├── health.py   # GET /api/v1/health
│   │   │           ├── notices.py  # GET /api/v1/notices (scaffold)
│   │   │           └── chat.py     # POST /api/v1/chat (scaffold)
│   │   ├── models/              # Pydantic request/response schemas
│   │   │   ├── notice.py
│   │   │   └── chat.py
│   │   └── services/            # Business logic layer (stubs for next phase)
│   │       ├── notice_fetcher.py
│   │       ├── pdf_reader.py
│   │       └── gemini_service.py
│   └── tests/
│       └── test_health.py       # Basic API health & scaffold tests
└── frontend/                    # React + TypeScript + Vite + Tailwind CSS
    ├── index.html
    ├── package.json
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── tsconfig.json
    ├── vite.config.ts           # Dev server with /api proxy to FastAPI
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── types/               # Shared TypeScript interfaces
        ├── services/            # Backend API client
        └── components/
            ├── layout/          # Header & Sidebar
            ├── chat/            # Chat container, bubbles, and input bar
            └── notices/         # Date filter bar UI
```

---

## Prerequisites

- **Python** 3.11+
- **Node.js** 18+ and **npm**
- A **Google Gemini API Key** (for future AI summarization features)

---

## Quick Start (Local Development)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the project root:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your `GEMINI_API_KEY` and `COLLEGE_NOTICE_BASE_URL` when ready.

---

### 2. Run the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

On macOS/Linux:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Base URL: `http://127.0.0.1:8000`
- Interactive Swagger Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/v1/health`

Run backend tests:

```powershell
pytest
```

---

### 3. Run the Frontend (React + Vite + Tailwind CSS)

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173`
- Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

---

## Planned Roadmap

1. **Public Notice Fetcher**: Scrape/fetch notices from configurable college portal URLs with caching and date filtering.
2. **PDF Reader Pipeline**: Download notice PDFs and extract clean structured text.
3. **Gemini API Integration**: Summarize single or date-filtered notices and answer student questions grounded in notice content.
4. **Citations & Source Links**: Link every chatbot answer back to the original college notice and PDF date.
