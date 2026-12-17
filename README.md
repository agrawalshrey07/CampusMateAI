# CampusMate AI

An AI-powered college information chatbot for **Madhav Institute of Technology and Science (MITS), Gwalior** that fetches official notices from MITS RSS feeds, downloads and extracts text from attached PDFs using PyMuPDF, persists and synchronizes notices in SQLite, and answers student questions grounded in official notice content using Google Gemini (`gemini-3.5-flash-lite`).

---

## Key Features

- **MITS Gwalior RSS Notice Sync:** Fetches notices across 8 official categories (`Academic`, `Examination`, `Admission`, `Scholarship`, `Events`, `Tenders`, `Recruitment`, `Notifications`), normalizes publication timestamps to UTC, and deduplicates cross-posted notices.
- **PDF Extraction & Caching:** Safely validates, downloads, and extracts text from attached notice PDFs (including multi-PDF notices) using PyMuPDF (`pymupdf`) with local JSON text caching.
- **SQLite Persistence & 24h Conditional Revalidation:** Stores notice metadata, extracted PDF text, and SHA-256/`ETag`/`Last-Modified` validators in SQLite, updating changed notices and revalidating existing PDFs at most once every 24 hours via HTTP `304 Not Modified`.
- **Grounded Gemini Chat API:** Ranks relevant notices and PDF excerpts by keyword and date/category filters, answers questions strictly from synchronized notices using `gemini-3.5-flash-lite`, and returns notice titles and source URLs.

---

## Project Structure

```text
CampusMateAI/
├── .env.example                      # Safe template for API keys and environment settings
├── .gitignore                        # Git ignore rules for Python, Node, .env, DBs, and caches
├── README.md                         # Project overview and local setup guide
├── backend/                          # Python FastAPI service
│   ├── requirements.txt              # Backend Python dependencies
│   ├── app/
│   │   ├── main.py                   # FastAPI app entrypoint, lifespan DB init, & CORS
│   │   ├── core/
│   │   │   └── config.py             # Pydantic Settings (loads env vars safely)
│   │   ├── db/
│   │   │   ├── database.py           # SQLite connection manager & schema/migrations
│   │   │   └── notice_repository.py  # Notice & PDF CRUD, date/category filters, and search
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py         # Versioned API router
│   │   │       └── endpoints/
│   │   │           ├── health.py     # GET /api/v1/health
│   │   │           ├── notices.py    # GET /api/v1/notices & GET /api/v1/notices/{id}
│   │   │           └── chat.py       # POST /api/v1/chat
│   │   ├── models/                   # Pydantic request/response schemas
│   │   │   ├── notice.py
│   │   │   ├── pdf.py
│   │   │   └── chat.py
│   │   └── services/                 # Modular business logic layer
│   │       ├── notice_fetcher.py     # MITS Gwalior RSS fetcher & parser
│   │       ├── pdf_reader.py         # PyMuPDF downloader, validator, & cache
│   │       ├── notice_sync.py        # RSS-to-SQLite sync & 24h PDF revalidation
│   │       ├── chat_context.py       # Keyword ranking, PDF excerpting, & citations
│   │       ├── gemini_service.py     # Google Gemini API client
│   │       └── chat_service.py       # End-to-end grounded chat orchestration
│   └── tests/
│       ├── test_health.py            # Root & health endpoint tests
│       ├── test_notice_fetcher.py    # RSS parsing & date-filter tests
│       ├── test_pdf_reader.py        # PDF validation, extraction, & cache tests
│       ├── test_notice_db_and_sync.py# SQLite repository, sync, & 24h revalidation tests
│       └── test_chat.py              # Chat ranking, Gemini integration, & citation tests
└── frontend/                         # React + TypeScript + Vite + Tailwind CSS
    ├── index.html
    ├── package.json
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── tsconfig.json
    ├── vite.config.ts                # Dev server with /api proxy to FastAPI
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── types/                    # Shared TypeScript interfaces
        ├── services/                 # Backend API client
        └── components/
            ├── layout/               # Header & Sidebar
            ├── chat/                 # Chat container, bubbles, and input bar
            └── notices/              # Date filter bar UI
```

---

## Prerequisites

- **Python** 3.11+
- **Node.js** 18+ and **npm**
- A **Google Gemini API Key**

---

## Quick Start (Local Development)

### 1. Configure Environment Variables

Copy `.env.example` to `backend/.env` (or `.env` in the project root):

On Windows PowerShell:

```powershell
Copy-Item .env.example backend\.env
```

On macOS/Linux:

```bash
cp .env.example backend/.env
```

Update `backend/.env` with your actual `GEMINI_API_KEY`. Default `GEMINI_MODEL` (`gemini-3.5-flash-lite`) and `COLLEGE_NOTICE_BASE_URL` (`https://web.mitsgwalior.in/`) are pre-configured.

---

### 2. Run the Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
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
- Synchronized Notices: `http://127.0.0.1:8000/api/v1/notices`
- Chatbot Endpoint: `POST http://127.0.0.1:8000/api/v1/chat`

Run backend tests:

```powershell
.\.venv\Scripts\pytest.exe -v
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
