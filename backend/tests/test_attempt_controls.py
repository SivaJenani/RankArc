import asyncio

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routes.attempts import router
from app.core.security import get_current_user
from app.db import get_db
from app.models.base import Base
from app.models.paper import Paper
from app.models.question import Question, Option
from app.models.user import User


def test_discontinue_is_owned_terminal_and_retryable():
    async def exercise():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        user = User(id=1, email="student@example.com", name="Student")
        async with sessions() as session:
            session.add(user)
            session.add(Paper(id=1, owner_id=1, title="Test paper", status="ready", meta='{"categories":[{"name":"Reasoning","q_start":1,"q_end":1,"count":1}]}'))
            session.add(Question(id=1, paper_id=1, question_number=1, question_text="Two plus two?", correct_option_id=1))
            session.add(Option(id=1, question_id=1, label="A", option_text="Four", is_correct=True))
            await session.commit()
        app = FastAPI()
        app.include_router(router)
        async def session_dependency():
            async with sessions() as session:
                yield session
        app.dependency_overrides[get_db] = session_dependency
        app.dependency_overrides[get_current_user] = lambda: user
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            started = await client.post("/start/1")
            assert started.status_code == 201
            assert started.json()["questions"][0]["section"] == "Reasoning"
            attempt_id = started.json()["attempt_id"]
            endpoint = f"/{attempt_id}/discontinue"
            app.dependency_overrides[get_current_user] = lambda: User(id=2, email="other@example.com", name="Other")
            assert (await client.post(endpoint)).status_code == 403
            app.dependency_overrides[get_current_user] = lambda: user
            assert (await client.post(endpoint)).json()["status"] == "discontinued"
            assert (await client.post(endpoint)).status_code == 200
            answers = {"answers": [{"question_id": 1, "selected_option_id": 1}]}
            assert (await client.post(f"/{attempt_id}/submit", json=answers)).status_code == 409
            history = (await client.get("/history")).json()
            assert history[0]["status"] == "discontinued"
            assert history[0]["score"] is None
            second = (await client.post("/start/1")).json()["attempt_id"]
            assert (await client.post(f"/{second}/submit", json=answers)).status_code == 200
            assert (await client.post(f"/{second}/discontinue")).status_code == 409
            assert (await client.get(f"/{second}/result")).json()["attempt"]["score"] == 100
        await engine.dispose()
    asyncio.run(exercise())
