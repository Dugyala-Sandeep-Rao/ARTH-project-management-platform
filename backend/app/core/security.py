"""Password hashing and JWT creation / validation.

* Passwords are hashed with Argon2id (via pwdlib), the current OWASP recommendation.
* Two token types are issued: short-lived ``access`` tokens and longer-lived
  ``refresh`` tokens. Each token carries a unique ``jti`` so it can be revoked
  (logout, refresh-token rotation).
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from app.core.exceptions import AuthenticationError

TokenType = Literal["access", "refresh"]

_password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _password_hash.verify(plain_password, hashed_password)
    except Exception:  # malformed hash etc. - never leak details
        return False


@dataclass(frozen=True)
class TokenPayload:
    subject: int
    jti: str
    token_type: TokenType
    expires_at: datetime


def create_token(user_id: int, token_type: TokenType) -> tuple[str, TokenPayload]:
    now = datetime.now(UTC)
    if token_type == "access":
        expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    else:
        expires_at = now + timedelta(days=settings.refresh_token_expire_days)

    payload = TokenPayload(subject=user_id, jti=uuid.uuid4().hex, token_type=token_type, expires_at=expires_at)
    claims = {
        "sub": str(user_id),
        "jti": payload.jti,
        "type": token_type,
        "iat": now,
        "exp": expires_at,
    }
    return jwt.encode(claims, settings.secret_key, algorithm=settings.jwt_algorithm), payload


def decode_token(token: str, expected_type: TokenType) -> TokenPayload:
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "jti", "type", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Token has expired", code="token_expired") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError("Invalid token", code="invalid_token") from exc

    if claims.get("type") != expected_type:
        raise AuthenticationError(f"Expected a {expected_type} token", code="invalid_token")

    try:
        subject = int(claims["sub"])
    except (TypeError, ValueError) as exc:
        raise AuthenticationError("Invalid token subject", code="invalid_token") from exc

    return TokenPayload(
        subject=subject,
        jti=claims["jti"],
        token_type=claims["type"],
        expires_at=datetime.fromtimestamp(claims["exp"], tz=UTC),
    )
