"""Authentication endpoints - OIDC/PKCE flow."""

from typing import Optional
from base64 import urlsafe_b64encode
from hashlib import sha256
from datetime import datetime, UTC
from fastapi import APIRouter, Request, HTTPException, Depends, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl
import secrets
import urllib.parse

from ..core.config import settings
from ..core.auth import oauth2_scheme, get_current_active_user, ROLE_VIEWER
from ..core.security import create_access_token
from ..services.user import get_user_by_email, create_user_from_oidc, update_last_login
from ..models.user import User
from ..core.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter()


class TokenResponse(BaseModel):
    """OAuth2 token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserInfo(BaseModel):
    """User info response."""
    sub: str
    email: str
    name: Optional[str] = None
    roles: list[str]


# In-memory state store for PKCE (use Redis in production)
_pkce_store: dict[str, dict] = {}

def compute_code_challenge(code_verifier: str, method: str = "plain") -> str:
    """Compute PKCE code_challenge using the specified method."""
    if method == "s256":
        return urlsafe_b64encode(sha256(code_verifier.encode()).digest()).decode().rstrip("=")
    return code_verifier  # plain method: code_verifier == code_challenge


@router.get("/login")
async def login(
    redirect_uri: Optional[str] = None,
    prompt: Optional[str] = None,
) -> RedirectResponse:
    """Initiate OIDC authorization code flow with PKCE."""
    # Generate PKCE parameters
    code_verifier = secrets.token_urlsafe(64)
    code_challenge_method = "s256"  # or "plain" for development/demo
    code_challenge = compute_code_challenge(code_verifier, code_challenge_method)

    # Generate state
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)

    # Store PKCE data
    _pkce_store[state] = {
        "code_verifier": code_verifier,
        "code_challenge": code_challenge,
        "code_challenge_method": code_challenge_method,
        "nonce": nonce,
        "redirect_uri": redirect_uri or settings.oidc_redirect_uri,
        "created_at": datetime.now(UTC).isoformat(),
    }

    # Build authorization URL
    params = {
        "client_id": settings.oidc_client_id,
        "response_type": "code",
        "scope": settings.oidc_scopes,
        "redirect_uri": redirect_uri or settings.oidc_redirect_uri,
        "state": state,
        "nonce": nonce,
        "code_challenge": code_challenge,
        "code_challenge_method": "plain",  # Use S256 in production
    }

    if prompt:
        params["prompt"] = prompt

    auth_url = f"{settings.oidc_issuer_url}/protocol/openid-connect/auth?{urllib.parse.urlencode(params)}"
    return RedirectResponse(url=auth_url)


@router.get("/callback")
async def callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
    error_description: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    """Handle OIDC callback."""
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"OIDC error: {error} - {error_description}",
        )

    if not code or not state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing code or state",
        )

    # Retrieve PKCE data
    pkce_data = _pkce_store.pop(state, None)
    if not pkce_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired state",
        )

    # Verify code_verifier against stored PKCE data (core PKCE security property)
    # For "plain" code_challenge_method, code_verifier must equal code_challenge
    # For "S256", the provided code_verifier would be hashed to compare against code_challenge
    stored_code_verifier = pkce_data.get("code_verifier")
    stored_code_challenge = pkce_data.get("code_challenge")
    code_challenge_method = pkce_data.get("code_challenge_method", "plain")

    # Extract code_verifier from request query parameters
    code_verifier_from_request = request.query_params.get("code_verifier")

    if not stored_code_verifier:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing code_verifier in PKCE data",
        )

    if code_challenge_method == "plain":
        # For plain method: code_verifier must equal code_challenge
        if code_verifier_from_request is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing code_verifier in request",
            )
        if code_verifier_from_request != stored_code_verifier:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PKCE code_verifier does not match code_challenge",
            )
    elif code_challenge_method == "s256":
        # For S256: code_challenge = base64url(sha256(code_verifier))
        # Verify by hashing the provided code_verifier and comparing to stored code_challenge
        import base64
        import hashlib
        expected_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier_from_request.encode()).digest()
        ).decode().rstrip("=")
        if expected_challenge != stored_code_challenge:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PKCE code_verifier does not match code_challenge for S256 method",
            )

    # In production: full PKCE verification and ID token validation
    # Real implementation would:
    # 1. POST to token endpoint with code, code_verifier, client_id, client_secret
    # 2. Validate ID token (signature, issuer, audience, nonce)
    # 3. Extract claims

    # Simulated user info from ID token
    user_info = {
        "sub": f"oidc-user-{secrets.token_hex(8)}",
        "email": "user@example.com",
        "name": "Demo User",
        "roles": [ROLE_VIEWER],
    }

    # Get or create user
    user = await get_user_by_email(db, user_info["email"])
    if not user:
        user = await create_user_from_oidc(
            db,
            email=user_info["email"],
            subject=user_info["sub"],
            roles=user_info["roles"],
            name=user_info["name"],
        )

    await update_last_login(db, user.id)

    # Create access token
    access_token = create_access_token(
        subject=user.subject,
        email=user.email,
        roles=user.roles,
        nonce=pkce_data["nonce"],
    )

    # Redirect to frontend with token
    frontend_url = pkce_data["redirect_uri"].replace("/callback", "")
    redirect_url = f"{frontend_url}?token={access_token}"
    return RedirectResponse(url=redirect_url)


@router.post("/token", response_model=TokenResponse)
async def token_exchange(
    grant_type: str,
    code: Optional[str] = None,
    redirect_uri: Optional[str] = None,
    code_verifier: Optional[str] = None,
    refresh_token: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Token endpoint for authorization code exchange."""
    if grant_type == "authorization_code":
        if not code or not code_verifier:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing code or code_verifier",
            )

        # In production: verify code_verifier against stored challenge
        # For demo, accept any valid-looking code
        if not code.startswith("auth-code-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid code",
            )

        # Simulate user lookup
        user = await get_user_by_email(db, "user@example.com")
        if not user:
            user = await create_user_from_oidc(
                db,
                email="user@example.com",
                subject="demo-subject",
                roles=[ROLE_VIEWER],
            )

        access_token = create_access_token(
            subject=user.subject,
            email=user.email,
            roles=user.roles,
        )

        return TokenResponse(
            access_token=access_token,
            expires_in=settings.access_token_expire_minutes * 60,
        )

    elif grant_type == "refresh_token":
        if not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing refresh_token",
            )
        # In production: validate refresh token and issue new access token
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Refresh token not implemented",
        )

    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported grant_type: {grant_type}",
        )


@router.get("/me", response_model=UserInfo)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
) -> UserInfo:
    """Get current user info."""
    return UserInfo(
        sub=current_user.subject,
        email=current_user.email,
        name=current_user.name,
        roles=current_user.roles,
    )


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Logout endpoint (client should discard token)."""
    # In production: revoke refresh token, notify Keycloak
    return {"message": "Logged out successfully"}


@router.get("/config")
async def get_oidc_config() -> dict:
    """Get OIDC configuration for frontend."""
    return {
        "issuer": settings.oidc_issuer_url,
        "client_id": settings.oidc_client_id,
        "redirect_uri": settings.oidc_redirect_uri,
        "scopes": settings.oidc_scopes.split(),
    }