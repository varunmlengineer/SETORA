"""Passwords, tokens and the dependencies that protect endpoints.

Session strategy
* Login issues a signed JWT (2 hours by default) and sets it in an HttpOnly,
  SameSite=Lax cookie, so page scripts cannot read it. API clients and the
  Swagger page may send the same token as ``Authorization: Bearer``.
* Every token carries a unique id (jti). Logging out stores that id in
  ``revoked_tokens``; a revoked token is rejected even though its signature
  is still valid.
* The role is always read from the database, never trusted from the token
  or from anything the browser sends.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.errors import forbidden, unauthorized
from app.models import RevokedToken, Role, User

_hasher = PasswordHasher()  # Argon2id with the library's recommended parameters


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def create_access_token(user: User, *, expires_in: timedelta | None = None) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + (expires_in or timedelta(minutes=settings.access_token_minutes))
    payload = {
        "sub": str(user.id),
        "role": user.role,  # informational only; authorisation uses the database value
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm), expires_at


def decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "jti", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise unauthorized("token_expired", "Your session has expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise unauthorized("invalid_token", "Your session is not valid. Please log in again.") from exc


def token_from_request(request: Request) -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.cookies.get(get_settings().cookie_name)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = token_from_request(request)
    if not token:
        raise unauthorized()
    payload = decode_token(token)
    if db.get(RevokedToken, payload["jti"]) is not None:
        raise unauthorized("token_revoked", "You have been logged out. Please log in again.")
    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError as exc:
        raise unauthorized("invalid_token", "Your session is not valid. Please log in again.") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized("invalid_token", "Your session is not valid. Please log in again.")
    request.state.token_payload = payload
    return user


def require_role(role: Role):
    def dependency(user: User = Depends(get_current_user)) -> User:
        if user.role != role.value:
            raise forbidden(
                f"This area is for {role.value.lower()} accounts only.", code="wrong_role"
            )
        return user

    return dependency


require_borrower = require_role(Role.BORROWER)
require_investor = require_role(Role.INVESTOR)
