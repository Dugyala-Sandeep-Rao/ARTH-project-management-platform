"""Registration, login, token refresh (with rotation) and logout (revocation)."""

from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.logging import get_logger
from app.core.security import TokenPayload, create_token, decode_token, hash_password, verify_password
from app.models.token import RevokedToken
from app.models.user import User
from app.schemas.user import AuthResponse, UserLogin, UserRegister, UserResponse

logger = get_logger(__name__)


def _issue_tokens(user: User) -> AuthResponse:
    access_token, _ = create_token(user.id, "access")
    refresh_token, _ = create_token(user.id, "refresh")
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def register(db: Session, data: UserRegister) -> AuthResponse:
    if get_user_by_email(db, data.email):
        raise ConflictError("An account with this email already exists", code="email_taken")

    user = User(name=data.name, email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # race between the check above and the insert
        db.rollback()
        raise ConflictError("An account with this email already exists", code="email_taken") from exc
    db.refresh(user)
    logger.info("User registered id=%s", user.id)
    return _issue_tokens(user)


def login(db: Session, data: UserLogin) -> AuthResponse:
    user = get_user_by_email(db, data.email)
    # Same message for unknown email and wrong password: no account enumeration.
    if user is None or not verify_password(data.password, user.hashed_password):
        raise AuthenticationError("Invalid email or password", code="invalid_credentials")
    logger.info("User logged in id=%s", user.id)
    return _issue_tokens(user)


def is_revoked(db: Session, jti: str) -> bool:
    return db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti)) is not None


def _revoke(db: Session, payload: TokenPayload) -> None:
    if not is_revoked(db, payload.jti):
        db.add(RevokedToken(jti=payload.jti, expires_at=payload.expires_at))


def refresh(db: Session, refresh_token: str) -> AuthResponse:
    payload = decode_token(refresh_token, "refresh")
    if is_revoked(db, payload.jti):
        raise AuthenticationError("Refresh token has been revoked", code="token_revoked")
    user = db.get(User, payload.subject)
    if user is None:
        raise AuthenticationError("User no longer exists", code="invalid_token")

    # Rotation: a refresh token can be used exactly once.
    _revoke(db, payload)
    db.commit()
    return _issue_tokens(user)


def logout(db: Session, access_payload: TokenPayload, refresh_token: str | None) -> None:
    _revoke(db, access_payload)
    if refresh_token:
        try:
            refresh_payload = decode_token(refresh_token, "refresh")
            if refresh_payload.subject == access_payload.subject:
                _revoke(db, refresh_payload)
        except AuthenticationError:
            pass  # an invalid refresh token is useless anyway
    # Housekeeping: expired entries are no longer needed.
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < datetime.now(UTC)))
    db.commit()
    logger.info("User logged out id=%s", access_payload.subject)
