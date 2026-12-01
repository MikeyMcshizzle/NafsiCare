"""Non-sensitive service health endpoint."""

from fastapi import APIRouter

from app.core.config import get_settings
from lsm_engine import LSMEngine

router = APIRouter(tags=["health"])
engine = LSMEngine()


@router.get("/health", summary="Check API service health")
def health() -> dict[str, str]:
    """Report that the API process is responding; no dependency checks yet."""
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }


@router.get("/capabilities", summary="List implemented backend capabilities")
def capabilities() -> dict[str, object]:
    """Describe available development capabilities and their safety limits."""
    return {
        "status": "development",
        "capabilities": [
            "health-check",
            "in-memory-lsm-key-value-engine",
            "password-sign-in",
            "clinician-owned-patients-and-notes",
            "risk-term-screen-on-note-save",
            "risk-flags-responses-and-log",
            "flag-reminders-and-daily-summary",
        ],
        "storage": {
            "persistent": False,
            "sensitive_data_allowed": False,
            "stats": engine.stats(),
        },
        "not_implemented": [
            "multi-factor-authentication",
            "supervisor-and-covering-clinician-access",
            "audit-log",
            "approved-risk-term-list",
            "push-and-sms-notifications",
            "langflow-integration",
            "clinical-workflows",
        ],
    }
