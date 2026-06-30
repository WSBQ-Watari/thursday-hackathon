import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
import os
import sys

# Add backend root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app
from app.database.db import get_db, Base
from app.core import auth_helper
# Create testing engine - file SQLite for tests
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_temp.db"
SYNC_DATABASE_URL = "sqlite:///./test_temp.db"
engine_test = create_async_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
async_session_maker_test = async_sessionmaker(bind=engine_test, class_=AsyncSession, expire_on_commit=False)

# Override database dependency
async def override_get_db():
    async with async_session_maker_test() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(autouse=True, scope="module")
def prepare_database():
    """
    Auto-initialize database tables synchronously before running tests.
    """
    from sqlalchemy import create_engine
    sync_engine = create_engine(SYNC_DATABASE_URL)
    Base.metadata.create_all(bind=sync_engine)
    sync_engine.dispose()
    yield
    # Remove temporary test database file
    if os.path.exists("./test_temp.db"):
        try:
            os.remove("./test_temp.db")
        except Exception:
            pass

@pytest.fixture
def client():
    """
    FastAPI testing client.
    """
    with TestClient(app) as c:
        yield c

def test_root_redirect(client):
    """
    Root / should redirect to static/index.html.
    """
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/static/index.html"

def test_guest_login_seed(client):
    """
    Tests logging in with the default guest credentials.
    """
    payload = {
        "email": "guest@thursday.ai",
        "password": "thursday"
    }
    response = client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == 200
    res_data = response.json()
    assert "access_token" in res_data
    assert res_data["user"]["email"] == "guest@thursday.ai"

def test_tasks_list_empty(client):
    """
    Verify listing tasks for default user (empty list initially).
    """
    response = client.get("/api/v1/tasks")
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_task_creation_with_ai(client):
    """
    Verify task creation endpoints.
    Should automatically compute completion_risk and estimated minutes using Gemini service mocks.
    """
    payload = {
        "title": "Write landing page mockup",
        "description": "Create a modern obsidian theme landing screen.",
        "deadline": None,
        "priority": "HIGH",
        "difficulty": "MEDIUM",
        "energy_required": "HIGH",
        "category": "Design"
    }
    response = client.post("/api/v1/tasks", json=payload)
    assert response.status_code == 201
    task = response.json()
    assert task["title"] == "Write landing page mockup"
    assert task["priority"] == "HIGH"
    assert "completion_risk" in task
    assert "estimated_minutes" in task

def test_dashboard_aggregator(client):
    """
    Verify GET /dashboard returns aggregates.
    """
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert "greeting" in data
    assert "focus_score" in data
    assert "completion_prediction" in data
    assert "today_timeline" in data
