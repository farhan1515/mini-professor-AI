from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.auth import hash_password, verify_password, create_token
from app.models.user import User
import time
import uuid

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_FAILED_LOGINS = 10
LOCKOUT_SECONDS = 15 * 60
# shortcut: per-process memory, so it resets on restart; use Redis if running more than one instance.
_failed_logins: dict[str, list[float]] = {}

class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=128)
    role: str  # "professor" or "student"

class LoginRequest(BaseModel):
    email: str
    password: str

@router.post("/register")
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    if data.role not in ["professor", "student"]:
        raise HTTPException(400, "Role must be professor or student")

    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Email already registered")

    user = User(
        id=uuid.uuid4(),
        name=data.name,
        email=data.email,
        hashed_password=hash_password(data.password),
        role=data.role
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_token({"user_id": str(user.id), "role": user.role, "name": user.name, "email": user.email})
    return {"success": True, "data": {"token": token, "user": {"id": str(user.id), "name": user.name, "role": user.role}}}

@router.post("/login")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    # Keyed by account, not IP: behind the host's proxy the client IP is not trustworthy
    key = data.email.strip().lower()
    now = time.monotonic()
    recent = [t for t in _failed_logins.get(key, []) if now - t < LOCKOUT_SECONDS]
    if len(recent) >= MAX_FAILED_LOGINS:
        raise HTTPException(429, "Too many failed attempts. Try again in 15 minutes.")

    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        _failed_logins[key] = recent + [now]
        raise HTTPException(401, "Invalid email or password")
    _failed_logins.pop(key, None)

    token = create_token({"user_id": str(user.id), "role": user.role, "name": user.name, "email": user.email})
    return {"success": True, "data": {"token": token, "user": {"id": str(user.id), "name": user.name, "role": user.role}}}