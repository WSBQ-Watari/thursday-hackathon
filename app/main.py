import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from app.config import settings
from app.database.db import engine, Base
from app.api.v1 import auth, tasks, calendar, ai, gmail, voice, dashboard, habits, analytics, notifications, settings as pref_settings, focus

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("thursday.main")

app = FastAPI(
    title="Thursday AI Executive Assistant API",
    description="Production-ready FastAPI backend powering the Thursday Executive Productivity suite.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup DB initialization
@app.on_event("startup")
async def on_startup():
    logger.info("Initializing database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized successfully.")

# Mount routers
app.include_router(auth.router, prefix="/api/v1")
app.include_router(tasks.router, prefix="/api/v1")
app.include_router(calendar.router, prefix="/api/v1")
app.include_router(ai.router, prefix="/api/v1")
app.include_router(gmail.router, prefix="/api/v1")
app.include_router(voice.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(habits.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(pref_settings.router, prefix="/api/v1")
app.include_router(focus.router, prefix="/api/v1")

# Ensure static directory exists
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)

# Mount Static Files
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root_redirect():
    """
    Redirect root requests to the frontend static dashboard.
    """
    return RedirectResponse(url="/static/index.html")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred.",
            "error_type": exc.__class__.__name__
        }
    )
