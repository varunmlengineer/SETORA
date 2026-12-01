"""Registration, login, logout and the current user."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.errors import conflict, unauthorized
from app.models import BorrowerProfile, InvestorProfile, RevokedToken, Role, User, utcnow
from app.schemas import AuthResponse, LoginRequest, Message, RegisterRequest, UserOut
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    token_from_request,
    verify_password,
)
from app.serializers import user_out

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# Verified against when the email is unknown, so that "no such user" and
# "wrong password" take about the same time and cannot be told apart.
_DUMMY_HASH = hash_password("setora-timing-equaliser")


def profile_completed(db: Session, user: User) -> bool:
    model = BorrowerProfile if user.role == Role.BORROWER.value else InvestorProfile
    return db.execute(select(model.id).where(model.user_id == user.id)).first() is not None


def _set_session_cookie(response: Response, token: str, expires_at: datetime) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=int((expires_at - datetime.now(timezone.utc)).total_seconds()),
        httponly=True,                 # not readable from JavaScript
        secure=settings.cookie_secure, # HTTPS only when enabled
        samesite="lax",                # not sent on cross-site POSTs
        path="/",
    )


def _auth_response(db: Session, user: User, response: Response) -> dict:
    token, expires_at = create_access_token(user)
    _set_session_cookie(response, token, expires_at)
    return {
        "user": user_out(user, profile_completed(db, user)),
        "access_token": token,
        "token_type": "bearer",
        "expires_at": expires_at,
    }


@router.post("/register", response_model=AuthResponse, status_code=201, summary="Create an account")
def register(body: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    """Create a borrower or investor account and start a session.

    The role is chosen once, here. No endpoint changes it afterwards.
    """
    if db.execute(select(User.id).where(User.email == body.email)).first():
        raise conflict("email_already_registered", "An account with this email already exists.")
    user = User(
        email=body.email,
        full_name=body.full_name,
        password_hash=hash_password(body.password),
        role=body.role.value,
        terms_accepted_at=utcnow(),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # two registrations with the same email at the same moment
        db.rollback()
        raise conflict("email_already_registered", "An account with this email already exists.") from exc
    return _auth_response(db, user, response)


@router.post("/login", response_model=AuthResponse, summary="Log in")
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    password_ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not password_ok or not user.is_active:
        raise unauthorized("invalid_credentials", "The email or password is incorrect.")
    return _auth_response(db, user, response)


@router.post("/logout", response_model=Message, summary="Log out and revoke the session")
def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payload = request.state.token_payload
    if db.get(RevokedToken, payload["jti"]) is None:
        db.add(
            RevokedToken(
                jti=payload["jti"],
                user_id=user.id,
                expires_at=datetime.fromtimestamp(payload["exp"], tz=timezone.utc),
            )
        )
        db.commit()
    response.delete_cookie(get_settings().cookie_name, path="/")
    return {"message": "You have been logged out."}


@router.get("/me", response_model=UserOut, summary="The logged-in user")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return user_out(user, profile_completed(db, user))


@router.post("/session/clear", response_model=Message, include_in_schema=False)
def clear_cookie(request: Request, response: Response):
    """Drop a stale cookie (used by the frontend when a session is no longer valid)."""
    if token_from_request(request):
        response.delete_cookie(get_settings().cookie_name, path="/")
    return {"message": "Session cleared."}
