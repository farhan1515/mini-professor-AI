import uuid
from datetime import datetime, timedelta
from jose import JWTError, jwt
import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from app.core.config import settings
from app.models.course import Course
from app.models.enrollment import Enrollment

security = HTTPBearer()

def hash_password(password: str) -> str:
    pwd_bytes = password.encode('utf-8')[:72]
    return bcrypt.hashpw(pwd_bytes, bcrypt.gensalt()).decode('utf-8')

def verify_password(plain: str, hashed: str) -> bool:
    try:
        pwd_bytes = plain.encode('utf-8')[:72]
        return bcrypt.checkpw(pwd_bytes, hashed.encode('utf-8'))
    except Exception:
        return False

def create_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(hours=48)
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")

def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    return decode_token(credentials.credentials)

async def require_professor(user=Depends(get_current_user)):
    if user.get("role") != "professor":
        raise HTTPException(status_code=403, detail="Professors only")
    return user

async def require_student(user=Depends(get_current_user)):
    if user.get("role") != "student":
        raise HTTPException(status_code=403, detail="Students only")
    return user

async def get_course_for(course_id: str, user: dict, db, owner: bool = False) -> Course:
    """Return the course only if this user owns it, or (owner=False) is enrolled in it."""
    try:
        cid = uuid.UUID(course_id)
    except ValueError:
        raise HTTPException(404, "Course not found")
    course = (await db.execute(select(Course).where(Course.id == cid))).scalar_one_or_none()
    if not course:
        raise HTTPException(404, "Course not found")
    uid = uuid.UUID(user["user_id"])
    if course.professor_id == uid:
        return course
    if not owner:
        enrolled = await db.execute(
            select(Enrollment.id).where(Enrollment.course_id == cid, Enrollment.student_id == uid).limit(1)
        )
        if enrolled.first():
            return course
    raise HTTPException(403, "You do not have access to this course")
