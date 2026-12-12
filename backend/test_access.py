"""Course access rules. Run: pip install aiosqlite && python test_access.py (from backend/)."""
import os, uuid, asyncio
from unittest.mock import patch

os.environ.update(DATABASE_URL="postgresql://u:p@localhost/x", OPENAI_API_KEY="test",
                  SECRET_KEY="test-secret-key-0123456789abcdef", QDRANT_URL="http://127.0.0.1:1")

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.main import app
from app.core.auth import create_token
from app.core.database import get_db, Base
from app.routers import chat
from app.models import User, Course, ProfessorPersona, Enrollment

engine = create_async_engine("sqlite+aiosqlite:///file:access?mode=memory&cache=shared&uri=true")
Session = async_sessionmaker(engine, expire_on_commit=False)
ids = {k: uuid.uuid4() for k in ("owner", "other_prof", "student", "outsider", "course", "draft")}

async def seed():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with Session() as db:
        for k in ("owner", "other_prof", "student", "outsider"):
            db.add(User(id=ids[k], email=f"{k}@x.test", name=k, hashed_password="x",
                        role="professor" if "prof" in k or k == "owner" else "student"))
        for k, published in (("course", True), ("draft", False)):
            db.add(Course(id=ids[k], name=k, professor_id=ids["owner"], professor_name="owner",
                          qdrant_collection=k, is_published=published))
        db.add(ProfessorPersona(course_id=ids["course"], professor_id=ids["owner"],
                                restrictions="secret", greeting_message="hi"))
        db.add(Enrollment(student_id=ids["student"], course_id=ids["course"]))
        await db.commit()

async def override():
    async with Session() as db:
        yield db

def auth(who, role):
    return {"Authorization": f"Bearer {create_token({'user_id': str(ids[who]), 'role': role, 'name': who})}"}

async def main():
    async with engine.connect():  # keeps the shared in-memory database alive
        await seed()
        app.dependency_overrides[get_db] = override
        await asyncio.to_thread(check)
    await engine.dispose()

async def no_context(**kwargs):
    return []  # no OpenAI or Qdrant calls in tests

def check():
    chat.retrieve_context = no_context
    c = TestClient(app)
    cid, draft = str(ids["course"]), str(ids["draft"])
    other, student, outsider, owner = (auth("other_prof", "professor"), auth("student", "student"),
                                       auth("outsider", "student"), auth("owner", "professor"))
    pdf = {"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}

    # another professor cannot touch this course
    for method, url, kw in [
        ("post", f"/courses/{cid}/publish", {}), ("post", f"/courses/{cid}/upload", {"files": pdf}),
        ("get", f"/courses/{cid}/documents", {}), ("post", f"/persona/{cid}", {"json": {}}),
        ("get", f"/analytics/{cid}", {}), ("delete", f"/voice/{cid}/voice", {}),
        ("post", f"/voice/{cid}/clone", {"files": pdf}),
    ]:
        r = getattr(c, method)(url, headers=other, **kw)
        assert r.status_code == 403, (url, r.status_code)

    # not enrolled / not logged in
    for url, body in [("/chat/", {"question": "q"}), ("/chat/quiz", {}), ("/chat/flashcards", {}),
                      ("/chat/summarize", {}), ("/chat/assignment-help", {"assignment_text": "a"}),
                      ("/voice/speak", {"text": "t"})]:
        body["course_id"] = cid
        assert c.post(url, json=body, headers=outsider).status_code == 403, url
        assert c.post(url, json=body).status_code in (401, 403), url
    for url in (f"/persona/{cid}", f"/voice/{cid}/status"):
        assert c.get(url, headers=outsider).status_code == 403, url

    # legitimate access still works, students get only the public persona fields
    assert "restrictions" not in c.get(f"/persona/{cid}", headers=student).json()["data"]
    assert c.get(f"/persona/{cid}", headers=owner).json()["data"]["restrictions"] == "secret"
    assert c.get(f"/courses/{cid}/documents", headers=owner).status_code == 200
    assert c.get(f"/voice/{cid}/status", headers=student).status_code == 200

    assert c.post(f"/courses/{draft}/enroll", headers=outsider).status_code == 404
    bad = {"course_id": cid, "question": "q", "history": [{"role": "system", "content": "x"}]}
    assert c.post("/chat/", json=bad, headers=student).status_code == 422

    # a failing AI summary must not wipe the real counts
    with patch("app.services.analytics.analyze_questions_with_ai", side_effect=RuntimeError("down")):
        c.post("/chat/", json={"course_id": cid, "question": "q", "history": []}, headers=student)
        stats = c.get(f"/analytics/{cid}", headers=owner).json()["data"]["stats"]
        assert stats["total_students"] == 1 and stats["total_questions"] == 1, stats

    weak = {"name": "n", "email": "new@x.test", "password": "short", "role": "student"}
    assert c.post("/auth/register", json=weak).status_code == 422
    assert c.post("/auth/register", json={**weak, "password": "long-enough-1"}).status_code == 200
    assert c.post("/auth/login", json={"email": "new@x.test", "password": "long-enough-1"}).status_code == 200
    guess = {"email": "new@x.test", "password": "wrong"}
    codes = [c.post("/auth/login", json=guess).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429], codes
    print("all checks OK")

asyncio.run(main())
