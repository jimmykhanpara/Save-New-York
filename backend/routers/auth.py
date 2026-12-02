"""Authentication, registration, session verification, password updates, and logout routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.config import JWT_EXPIRE_MINUTES, OAUTH_PROVIDERS
from backend.core.security import (
    create_access_token,
    hash_password,
    require_user,
    revoke_token,
    verify_password,
)
from backend.database import get_db
from backend.models import Personnel, User
from backend.schemas import LoginRequest, ProfileUpdateRequest, RegisterRequest
from backend.services import serialize_user, utc_now_iso

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    ident = payload.username.strip().lower()
    user = (
        db.query(User)
        .filter(or_(User.username == ident, User.email == ident))
        .first()
    )
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username/email or password.")

    token = create_access_token(user)
    unit = db.query(Personnel).filter(Personnel.id == user.personnel_id).first() if user.personnel_id else None
    return {
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "expires_in": JWT_EXPIRE_MINUTES * 60,
        "user": serialize_user(user, unit),
    }


@router.post("/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    uname = payload.username.strip().lower()
    email = payload.email.strip().lower() if payload.email and payload.email.strip() else None

    if db.query(User.id).filter(User.username == uname).first():
        raise HTTPException(status_code=409, detail="Username is already taken.")
    if email and db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    unit = None
    if payload.personnel_id:
        unit = db.query(Personnel).filter(Personnel.id == payload.personnel_id).first()
        if not unit:
            raise HTTPException(status_code=404, detail="Selected personnel unit not found.")

    user = User(
        username=uname,
        email=email,
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
        personnel_id=unit.id if unit else None,
        is_active=True,
        created_at=utc_now_iso(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return {
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "expires_in": JWT_EXPIRE_MINUTES * 60,
        "user": serialize_user(user, unit),
    }


@router.get("/me")
def me(db: Session = Depends(get_db), user: User = Depends(require_user)):
    unit = db.query(Personnel).filter(Personnel.id == user.personnel_id).first() if user.personnel_id else None
    return {"user": serialize_user(user, unit)}


@router.patch("/me")
def update_profile(payload: ProfileUpdateRequest, db: Session = Depends(get_db), user: User = Depends(require_user)):
    if payload.full_name:
        user.full_name = payload.full_name.strip()
    if payload.email is not None:
        clean_email = payload.email.strip().lower() or None
        if clean_email:
            clash = db.query(User.id).filter(User.email == clean_email, User.id != user.id).first()
            if clash:
                raise HTTPException(status_code=409, detail="Email is already used by another account.")
        user.email = clean_email
    if payload.new_password:
        if not payload.current_password or not verify_password(payload.current_password, user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        user.password_hash = hash_password(payload.new_password)

    db.commit()
    db.refresh(user)
    unit = db.query(Personnel).filter(Personnel.id == user.personnel_id).first() if user.personnel_id else None
    return {"user": serialize_user(user, unit)}


@router.post("/logout")
def logout(authorization: str | None = Header(default=None), _user: User = Depends(require_user)):
    if authorization and authorization.startswith("Bearer "):
        revoke_token(authorization[7:].strip())
    return {"status": "signed_out"}


@router.get("/oauth/providers")
def oauth_providers():
    return {
        "providers": OAUTH_PROVIDERS,
        "message": "Set GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET or APPLE_CLIENT_ID to enable SSO.",
    }
