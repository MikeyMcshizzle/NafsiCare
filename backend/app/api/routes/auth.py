"""Sign-in, sign-out and session endpoints."""

from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator

from app.auth import security, store
from app.core.config import get_settings

COOKIE_NAME = "nafsi_session"


def no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def same_origin(request: Request) -> None:
    """Refuse state-changing requests sent by another website."""
    origin = request.headers.get("origin")
    if origin is None:  # Not a browser cross-site request.
        return
    if urlsplit(origin).netloc == request.headers.get("host"):
        return
    if origin in get_settings().cors_origins:
        return
    raise HTTPException(status_code=403, detail="Request origin is not allowed.")


router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(no_store)])

SessionCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=security.MAX_PASSWORD_LENGTH)

    @field_validator("email", "password")
    @classmethod
    def must_be_text(cls, value: str) -> str:
        value.encode("utf-8")  # Raises ValueError for unpaired surrogate characters.
        return value


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str


def public_user(user) -> UserResponse:
    return UserResponse(id=user["id"], email=user["email"], full_name=user["full_name"], role=user["role"])


def cookie_options() -> dict:
    return {
        "key": COOKIE_NAME,
        "path": "/",
        "httponly": True,
        "samesite": "strict",
        # HTTPS only everywhere except local development.
        "secure": get_settings().environment != "development",
    }


def require_session(token: str | None, *, touch: bool = False):
    user = store.session_user(token, touch=touch) if token else None
    if not user:
        raise HTTPException(
            status_code=401, detail="Not signed in.", headers={"Cache-Control": "no-store"}
        )
    return user


def watching_user(token: SessionCookie = None):
    """For screens that poll on a timer. Polling must never delay the idle sign-out."""
    return require_session(token, touch=False)


def current_user(token: SessionCookie = None):
    """Dependency for protected endpoints. A request to one counts as activity."""
    return require_session(token, touch=True)


@router.post("/login", response_model=UserResponse, dependencies=[Depends(same_origin)])
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    old_token: SessionCookie = None,
) -> UserResponse:
    email = store.normalise_email(body.email)
    # A forwarding header can be forged, and Uvicorn may copy it into request.client.
    # Until a trusted proxy is configured, all such requests share one bucket.
    if "x-forwarded-for" in request.headers:
        address = "forwarded"
    else:
        address = request.client.host if request.client else "unknown"

    wait = store.reserve_attempt(email, address)
    if wait:
        minutes = (wait + 59) // 60
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Try again in about {minutes} minute(s).",
            headers={"Retry-After": str(wait), "Cache-Control": "no-store"},
        )

    result = store.sign_in(email, body.password, address)
    if not result:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password.",
            headers={"Cache-Control": "no-store"},
        )

    token, user = result
    if old_token:
        store.end_session(old_token)
    response.set_cookie(value=token, **cookie_options())
    return public_user(user)


@router.get("/me", response_model=UserResponse)
def me(token: SessionCookie = None) -> UserResponse:
    """Check the session without extending it, so background checks cannot keep it alive."""
    return public_user(require_session(token))


@router.post("/activity", status_code=204, dependencies=[Depends(same_origin)])
def activity(user=Depends(current_user)) -> None:
    """The browser calls this while the clinician is actively using the app."""


@router.post("/logout", status_code=204, dependencies=[Depends(same_origin)])
def logout(response: Response, token: SessionCookie = None) -> None:
    if token:
        store.end_session(token)
    response.delete_cookie(**cookie_options())
