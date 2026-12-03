"""Authentication, registration, Google & Apple OAuth, session verification, and logout routes."""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import hmac
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen


from fastapi import APIRouter, Depends, Form, Header, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from backend.core.config import ROLE_ACCESS_PINS 
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.core.config import DEMO_MODE, JWT_EXPIRE_MINUTES, OAUTH_PROVIDERS
from backend.core.security import (
    create_access_token,
    hash_password,
    require_user,
    revoke_token,
    verify_password,
)
from backend.database import get_db
from backend.models import Personnel, User
from backend.schemas import LoginRequest, OAuthCompleteRequest, ProfileUpdateRequest, RegisterRequest
from backend.services import serialize_user, utc_now_iso

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
_OAUTH_STATES: set[str] = set()

def _verify_role_pin(role: str, provided_pin: str | None) -> None:
    expected = ROLE_ACCESS_PINS.get(role)
    if not expected:
        return  # Citizen role requires no PIN
    if not provided_pin or not hmac.compare_digest(provided_pin.strip(), expected):
        raise HTTPException(
            status_code=403,
            detail=f"Valid 4-digit access PIN required for {role} role.",
        )


def _upsert_oauth_user(db: Session, provider: str, email: str, full_name: str) -> User:
    clean_email = email.strip().lower()
    user = db.query(User).filter(User.email == clean_email).first()
    if user:
        if user.role in ROLE_ACCESS_PINS:
            raise HTTPException(
                status_code=403,
                detail="Google and Apple sign-in are only available for citizen accounts. Staff must sign in with username, password, and role PIN.",
            )
        if not user.oauth_provider:
            user.oauth_provider = provider
            db.commit()
            db.refresh(user)
        return user

    base_uname = re.sub(r"[^a-zA-Z0-9_.-]+", "", clean_email.split("@")[0])[:48] or f"{provider}_user"
    uname = base_uname
    suffix = 1
    while db.query(User.id).filter(User.username == uname).first():
        suffix += 1
        uname = f"{base_uname}{suffix}"

    user = User(
        username=uname,
        email=clean_email,
        full_name=full_name.strip() or uname,
        role="citizen",
        password_hash=hash_password(secrets.token_hex(24)),
        oauth_provider=provider,
        is_active=True,
        created_at=utc_now_iso(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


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

    _verify_role_pin(user.role, payload.role_pin)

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

    _verify_role_pin(payload.role, payload.role_pin)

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
        "demo_oauth_enabled": DEMO_MODE,
    }


@router.post("/oauth/complete")
def oauth_complete(payload: OAuthCompleteRequest, db: Session = Depends(get_db)):
    """Completes Google or Apple SSO account sign-in/provisioning in demo/local environments."""
    if not DEMO_MODE and not OAUTH_PROVIDERS.get(payload.provider):
        raise HTTPException(status_code=503, detail=f"{payload.provider.title()} OAuth requires server credentials.")
    user = _upsert_oauth_user(db, payload.provider, payload.email, payload.full_name)
    token = create_access_token(user)
    unit = db.query(Personnel).filter(Personnel.id == user.personnel_id).first() if user.personnel_id else None
    return {
        "token": token,
        "access_token": token,
        "token_type": "bearer",
        "expires_in": JWT_EXPIRE_MINUTES * 60,
        "user": serialize_user(user, unit),
    }


@router.get("/oauth/google/login")
def oauth_google_login(request: Request):
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    if not client_id:
        raise HTTPException(status_code=503, detail="GOOGLE_CLIENT_ID not configured.")
    state = secrets.token_urlsafe(16)
    _OAUTH_STATES.add(state)
    callback_url = str(request.url_for("oauth_google_callback"))
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": callback_url,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}")


@router.get("/oauth/google/callback")
def oauth_google_callback(request: Request, code: str = Query(...), state: str = Query(...), db: Session = Depends(get_db)):
    if state not in _OAUTH_STATES:
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")
    _OAUTH_STATES.discard(state)

    client_id = os.environ.get("GOOGLE_CLIENT_ID", "")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "")
    body = urlencode(
        {
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": str(request.url_for("oauth_google_callback")),
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    token_req = UrlRequest("https://oauth2.googleapis.com/token", data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urlopen(token_req, timeout=10) as resp:
        token_data = json.loads(resp.read().decode("utf-8"))
    info_req = UrlRequest("https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {token_data['access_token']}"})
    with urlopen(info_req, timeout=10) as resp:
        profile = json.loads(resp.read().decode("utf-8"))

    user = _upsert_oauth_user(db, "google", profile["email"], profile.get("name", profile["email"]))
    jwt_token = create_access_token(user)
    return RedirectResponse(f"/#oauth_token={jwt_token}")


@router.get("/oauth/apple/login")
def oauth_apple_login(request: Request):
    client_id = os.environ.get("APPLE_CLIENT_ID")
    if not client_id:
        raise HTTPException(status_code=503, detail="APPLE_CLIENT_ID not configured.")
    state = secrets.token_urlsafe(16)
    _OAUTH_STATES.add(state)
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": str(request.url_for("oauth_apple_callback")),
            "response_type": "code id_token",
            "response_mode": "form_post",
            "scope": "name email",
            "state": state,
        }
    )
    return RedirectResponse(f"https://appleid.apple.com/auth/authorize?{params}")


@router.post("/oauth/apple/callback")
def oauth_apple_callback(id_token: str = Form(...), state: str = Form(...), user_json: str | None = Form(default=None, alias="user"), db: Session = Depends(get_db)):
    if state not in _OAUTH_STATES:
        raise HTTPException(status_code=400, detail="Invalid OAuth state.")
    _OAUTH_STATES.discard(state)

    payload_part = id_token.split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload_part + "=" * (-len(payload_part) % 4)).decode("utf-8"))
    email = claims.get("email")
    if not email:
        raise HTTPException(status_code=400, detail="Apple ID token did not return an email.")
    name = email.split("@")[0]
    if user_json:
        try:
            u = json.loads(user_json).get("name", {})
            full = f"{u.get('firstName', '')} {u.get('lastName', '')}".strip()
            if full:
                name = full
        except Exception:
            pass
    user = _upsert_oauth_user(db, "apple", email, name)
    jwt_token = create_access_token(user)
    return RedirectResponse(f"/#oauth_token={jwt_token}", status_code=303)
