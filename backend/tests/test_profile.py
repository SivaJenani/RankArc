import asyncio
from io import BytesIO

from docx import Document
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.routes.profile import router
from app.core.security import get_current_user
from app.db import get_db
from app.models.base import Base
from app.models.profile import AspirantProfile
from app.models.user import User
from app.services.syllabus import evaluate_syllabus
from app.services.syllabus import syllabus_error


def test_syllabus_document_type_validation():
    paper = 'SSC syllabus\n' + '\n'.join(
        f'{i}. Choose the correct answer. (A) One (B) Two (C) Three (D) Four\nCorrect Ans: B'
        for i in range(1, 5))
    assert 'question paper or answer key' in syllabus_error(paper)
    assert syllabus_error('Answer Key\n1 B\n2 C\n3 A')
    assert syllabus_error('A document about Indian history and geography without a syllabus heading.')
    assert syllabus_error('SSC syllabus\nGeneral Intelligence and Reasoning\nAnalogies and classification') is None


def test_pasted_topic_outline_does_not_require_syllabus_title():
    text = '''1. Quantitative Aptitude (Mathematics)
• Arithmetic. Covers percentages, ratio and proportion, averages, simple and compound interest, profit and loss.
• Algebra. Includes basic algebraic identities, elementary surds, and graphs of linear equations.
• Geometry and Mensuration. Focuses on triangles, congruence and similarity, circles, quadrilaterals and regular polygons.'''
    assert syllabus_error(text) is None
    assert syllabus_error('1. Choose the correct answer?\n2. What is the capital?\n3. Find the missing number?')
    assert syllabus_error('1. Shopping list\n• Buy bread\n• Buy')


def test_topic_matching_ignores_generic_exam_words():
    result = evaluate_syllabus("Indian history and culture\nGeneral examination questions", [
        {"question_text": "Discuss Indian history in the medieval period."},
        {"question_text": "General examination questions"},
    ])
    assert result["questions_checked"] == 2
    assert result["matched_topics"] == [{"topic": "Indian history and culture", "question_count": 1}]


def test_profile_upload_persistence_isolation_and_exam_change():
    async def exercise():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        app = FastAPI()
        app.include_router(router)
        user = User(id=1, name="Student", email="student@example.com")
        async def session_dependency():
            async with sessions() as session:
                yield session
        app.dependency_overrides[get_db] = session_dependency
        app.dependency_overrides[get_current_user] = lambda: user
        document = Document()
        document.add_paragraph("TNPSC official syllabus for the examination")
        document.add_paragraph("Indian history and culture\nIndian geography and climate")
        buffer = BytesIO()
        document.save(buffer)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            assert (await client.get("/")).json()["exam"] == ""
            response = await client.put("/", data={"exam_type": "TNPSC"}, files={"syllabus": ("syllabus.docx", buffer.getvalue())})
            assert response.status_code == 200
            assert response.json()["syllabus_filename"] == "syllabus.docx"
            assert (await client.put("/", data={"exam_type": "TNPSC"})).json()["syllabus_filename"] == "syllabus.docx"
            wrong = Document()
            wrong.add_paragraph('Question Paper')
            for i in range(4):
                wrong.add_paragraph(f'{i + 1}. Choose an answer. (A) One (B) Two (C) Three (D) Four')
            wrong_buffer = BytesIO()
            wrong.save(wrong_buffer)
            rejected = await client.put('/', data={'exam_type': 'SSC'}, files={'syllabus': ('official-syllabus.docx', wrong_buffer.getvalue())})
            assert rejected.status_code == 422
            assert 'question paper or answer key' in rejected.json()['detail']
            assert (await client.get('/')).json() == {'exam': 'TNPSC', 'syllabus_filename': 'syllabus.docx'}
            rejected = await client.put("/", data={"exam_type": "UPSC"}, files={"syllabus": ("bad.pdf", b"broken")})
            assert rejected.status_code == 422
            assert (await client.get("/")).json()["exam"] == "TNPSC"
            pasted = '1. General Studies\n• Indian history and culture\n• Indian geography and climate'
            response = await client.put('/', data={'exam_type': 'TNPSC', 'syllabus_text': pasted})
            assert response.status_code == 200
            assert response.json()['syllabus_filename'] == 'Pasted syllabus text'
            async with sessions() as session:
                assert (await session.get(AspirantProfile, 1)).syllabus_text == pasted
            for invalid in ('', 'Answer Key\n1 B\n2 C\n3 A' * 4):
                assert (await client.put('/', data={'exam_type': 'TNPSC', 'syllabus_text': invalid})).status_code == 422
            response = await client.put('/', data={'exam_type': 'TNPSC'}, files={'syllabus': ('topics.txt', pasted.encode('utf-8-sig'))})
            assert response.status_code == 200
            assert response.json()['syllabus_filename'] == 'topics.txt'
            response = await client.put('/', data={'exam_type': 'TNPSC', 'syllabus_text': pasted}, files={'syllabus': ('topics.txt', pasted.encode())})
            assert response.status_code == 422
            response = await client.put('/', data={'exam_type': 'TNPSC'}, files={'syllabus': ('topics.txt', b'\xff\xfe\x00')})
            assert response.status_code == 422
            app.dependency_overrides[get_current_user] = lambda: User(id=2, name="Other", email="other@example.com")
            assert (await client.get("/")).json()["syllabus_filename"] is None
            app.dependency_overrides[get_current_user] = lambda: user
            changed = await client.put("/", data={"exam_type": "Other", "custom_exam": "NEET"})
            assert changed.json() == {"exam": "NEET", "syllabus_filename": None}
            async with sessions() as session:
                assert (await session.get(AspirantProfile, 1)).syllabus_text is None
        await engine.dispose()
    asyncio.run(exercise())
