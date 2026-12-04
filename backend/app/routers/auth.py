from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_access_token_payload, get_current_user
from app.core.security import TokenPayload
from app.database.connection import get_db
from app.models.user import User
from app.schemas.common import DataResponse, ErrorResponse
from app.schemas.user import AuthResponse, LogoutRequest, RefreshRequest, UserLogin, UserRegister, UserResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])

UNAUTHORIZED = {401: {"model": ErrorResponse, "description": "Missing, invalid, expired or revoked token"}}


@router.post(
    "/register",
    response_model=DataResponse[AuthResponse],
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse, "description": "Email already registered"}},
)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Create an account and return an access/refresh token pair."""
    return DataResponse(data=auth_service.register(db, payload))


@router.post("/login", response_model=DataResponse[AuthResponse], responses=UNAUTHORIZED)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """Exchange email + password for an access/refresh token pair."""
    return DataResponse(data=auth_service.login(db, payload))


@router.post("/refresh", response_model=DataResponse[AuthResponse], responses=UNAUTHORIZED)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    """Rotate tokens: the refresh token used here is revoked and a new pair is issued."""
    return DataResponse(data=auth_service.refresh(db, payload.refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, responses=UNAUTHORIZED)
def logout(
    payload: LogoutRequest | None = None,
    token: TokenPayload = Depends(get_access_token_payload),
    db: Session = Depends(get_db),
):
    """Revoke the current access token (and the refresh token, if supplied)."""
    auth_service.logout(db, token, payload.refresh_token if payload else None)


@router.get("/me", response_model=DataResponse[UserResponse], responses=UNAUTHORIZED)
def me(current_user: User = Depends(get_current_user)):
    return DataResponse(data=UserResponse.model_validate(current_user))
