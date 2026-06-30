# Thursday - AI Executive Assistant Backend

Thursday is a premium, DeepMind-inspired AI Executive Productivity Assistant designed to help users proactively complete tasks before deadlines. This is the complete, production-ready backend built with FastAPI, Pydantic V2, SQLAlchemy 2.0, Supabase, Google Gemini API, and Firebase.

---

## Technical Stack
- **Python**: 3.12
- **FastAPI**: Asynchronous web core and API router.
- **SQLAlchemy 2.0**: Database ORM with full support for Supabase PostgreSQL and fallback SQLite support.
- **Google Gemini API (`google-generativeai`)**: Powers structured daily planning, task estimations, deadline risk predictions, calendar adjustments, and voice intents.
- **Firebase / JWT**: Protected API route middlewares.
- **Tailwind CSS & WebGL**: Embedded front-end served directly from the FastAPI static mount.

---

## Folder Structure
```
backend/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── auth.py          # Firebase & Guest JWT logic
│   │       ├── tasks.py         # CRUD + AI Risk evaluation
│   │       ├── calendar.py      # Google Sync & AI Rebuild
│   │       ├── ai.py            # Planner, Priority engine details
│   │       ├── gmail.py         # Gmail syncing & AI extraction
│   │       ├── voice.py         # Voice transcripts intent execution
│   │       ├── dashboard.py     # Aggregated view metrics
│   │       ├── habits.py        # Habits tracker & streaks
│   │       ├── analytics.py     # Focus trends curves
│   │       ├── notifications.py # Smart FCM push triggers
│   │       ├── settings.py      # Personal start/end preferences
│   │       └── focus.py         # Pomodoro timers & actual time logs
│   ├── core/
│   │   └── auth_helper.py       # JWT verification & default user seeds
│   ├── database/
│   │   └── db.py                # Database async connection pooling
│   ├── models/
│   │   └── models.py            # SQLAlchemy model schemas (14 tables)
│   ├── schemas/
│   │   └── schemas.py           # Pydantic validation request/response formats
│   ├── services/
│   │   ├── gemini_service.py    # Structured Gemini prompts & fallbacks
│   │   ├── google_service.py    # Google Calendar & Gmail stubs
│   │   └── notification_service.py # FCM stub notifications
│   ├── prompts/
│   │   └── templates.py         # Gemini System instruction templates
│   ├── static/
│   │   └── index.html           # High-fidelity Liquid Glass SPA dashboard
│   ├── tests/
│   │   └── test_api.py          # Pytest unit tests suite
│   └── main.py                  # App entry & static file mounts
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

---

## Environment Configuration
Copy `.env.example` to `.env` and configure:
- `DATABASE_URL`: Set to your Supabase connection string. Defaults to SQLite local: `sqlite+aiosqlite:///./thursday.db`.
- `GEMINI_API_KEY`: API Key for the Google Gemini Developer platform. If left blank, the backend falls back to Mock rules.
- `JWT_SECRET`: Security secret for auth tokens.
- `FIREBASE_PROJECT_ID` / `FIREBASE_PRIVATE_KEY`: Firebase Admin SDK credentials.

---

## Setup & Running Locally

### 1. Standard Python Setup
Create a virtual environment, activate it, and install dependencies:
```bash
# Navigate to backend directory
cd backend

# Create virtual env
python -m venv venv
venv\Scripts\activate

# Install requirements
pip install -r requirements.txt

# Run the dev server
uvicorn app.main:app --reload
```
Open `http://localhost:8000` in your web browser. The app will automatically redirect to the static dashboard at `/static/index.html`.

### 2. Docker Setup
Run the complete containerized stack (including FastAPI and a Redis caching node):
```bash
docker-compose up --build
```

---

## Testing Verification
Execute the automated test suite checking database tables, tasks creation, auth, and planner aggregations:
```bash
pytest app/tests/
```

---

## API Endpoints List

### Authentication
- `POST /api/v1/auth/login`: Handles credential exchanges. Returns JWT and user context.
- `POST /api/v1/auth/logout`: Invalidates session.
- `GET /api/v1/auth/me`: Returns active user profile.

### Dashboard
- `GET /api/v1/dashboard`: Returns aggregate focus score, completion rates, timeline cards, MIT task, and AI quotes.

### Tasks
- `GET /api/v1/tasks`: List user tasks with pagination, filters, sorting, and search.
- `POST /api/v1/tasks`: Register task. Triggers Gemini time estimate.
- `PATCH /api/v1/tasks/{id}`: Modify title/deadline. Re-estimates completion risks.
- `DELETE /api/v1/tasks/{id}`: Soft delete.
- `POST /api/v1/tasks/archive`: Bulk archives completed.

### AI Reasoning
- `POST /api/v1/ai/plan`: Generates daily optimized schedules.
- `POST /api/v1/ai/prioritize`: Orders tasks and appends AI justification comments.
- `POST /api/v1/ai/focus`: Returns context-aware Pomodoro coaching tips.
- `POST /api/v1/ai/weekly-plan`: Formulates weekly summaries.

### Calendar
- `GET /api/v1/calendar`: Returns active calendar syncs.
- `POST /api/v1/calendar/sync`: Import Google Calendar meetings.
- `POST /api/v1/calendar/rebuild`: Triggers AI Planner schedule reconstruction.

### Voice & Gmail
- `POST /api/v1/voice`: Executes voice actions (e.g., 'create task', 'start focus mode') from vocal transcripts.
- `POST /api/v1/gmail/sync`: Downloads mock inbox messages and filters tasks.
- `POST /api/v1/gmail/extract/{id}`: Adds identified email items to the active task list.

---

## Production Deployment

### Fly.io
```bash
fly launch
fly deploy
```

### Railway
1. Push this workspace folder to a GitHub repository.
2. Link the repository to Railway.
3. Configure target `.env` variables under the deployment panel.
4. Set start command to: `uvicorn app.main:app --host 0.0.0.0 --port ${PORT}`.
