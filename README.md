# Cehpoint Multilingual Support Desk

Production-grade multilingual customer support helpdesk supporting English, Hindi (Devanagari), Bangla (Bengali script), romanised Hinglish, and romanised Banglish.

## Project Structure

```text
cehpoint/
├── settings.json                     # Central configuration (LLM endpoint, thresholds, SLAs)
├── data/
│   ├── synthetic_tickets.json        # 600 labelled multilingual support tickets
│   └── cehpoint_helpdesk.db          # SQLite database (auto-created on startup/seed)
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                   # FastAPI entrypoint & lifespan seeding
│   │   ├── config.py                 # settings.json loader
│   │   ├── database.py               # SQLAlchemy SQLite engine & sessions
│   │   ├── models.py                 # users, queues, tickets, messages, routing_rules, corrections
│   │   ├── schemas.py                # Pydantic request/response schemas
│   │   ├── routers/
│   │   │   ├── queues.py             # GET /api/queues
│   │   │   └── tickets.py            # POST /api/tickets, /import, GET /api/tickets
│   │   └── services/
│   │       └── ticket_service.py     # Ticket creation, CEH-XXXX numbering, queue counts
│   ├── scripts/
│   │   ├── generate_dataset.py       # Reproducible 600-ticket dataset generator
│   │   └── seed_db.py                # Default queues, starter users, and routing rules seeder
│   └── tests/
│       └── test_day1_api.py          # Backend API & dataset tests
└── frontend/
    ├── package.json                  # React + Vite + Tailwind CSS
    └── src/
        ├── pages/SubmitPage.tsx      # /submit customer intake form
        └── pages/WorkspacePage.tsx   # /workspace two-pane queue + ticket table
```

## Quick Start (Local)

### 1. Backend Setup
```powershell
cd c:\cehpoint\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.generate_dataset
.\.venv\Scripts\python.exe -m scripts.seed_db
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup
```powershell
cd c:\cehpoint\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

### 3. Verify
- Customer Intake Portal: `http://127.0.0.1:5173/submit`
- Agent Workspace: `http://127.0.0.1:5173/workspace`
- API Health Check: `http://127.0.0.1:8000/api/health`
- Backend Tests: `.\.venv\Scripts\python.exe -m pytest -v`
