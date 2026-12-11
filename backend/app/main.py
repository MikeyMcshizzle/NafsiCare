"""FastAPI application entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.alerts import router as alerts_router
from app.api.routes.auth import router as auth_router
from app.api.routes.findings import router as findings_router
from app.api.routes.flags import router as flags_router
from app.api.routes.questions import router as questions_router
from app.api.routes.health import router as health_router
from app.api.routes.patients import router as patients_router
from app.audit import AuditError
from app.auth import store
from app.api.routes.appointments import router as appointments_router
from app.clinical import alerts as clinical_alerts
from app.clinical import diary as clinical_diary
from app.clinical import findings as clinical_findings
from app.clinical import flags as clinical_flags
from app.clinical import ledger as clinical_ledger
from app.clinical import store as clinical_store
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


async def run_timer() -> None:
    """Reminders and summaries run inside this process. Run only one server process."""
    while True:
        await asyncio.to_thread(clinical_alerts.safe_tick)
        await asyncio.sleep(settings.scheduler_interval_seconds)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.init_db()
    with store.connect() as db:
        db.executescript(clinical_store.SCHEMA)
        db.executescript(clinical_diary.SCHEMA)
        db.executescript(clinical_findings.SCHEMA)
        db.executescript(clinical_ledger.SCHEMA)
        db.executescript(clinical_flags.SCHEMA)
        db.executescript(clinical_alerts.SCHEMA)
    clinical_alerts.migrate()
    timer = asyncio.create_task(run_timer()) if settings.scheduler_enabled else None
    try:
        yield
    finally:
        if timer:
            timer.cancel()
            with suppress(asyncio.CancelledError):
                await timer


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    version=settings.app_version,
    description="Backend foundation for the Psychiatry AI Platform.",
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

# Refuses requests addressed to other host names (DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)


@app.exception_handler(AuditError)
async def audit_failed(request, error):
    # Nothing was changed or shown: an action that cannot be recorded is not allowed.
    return JSONResponse(
        status_code=503,
        content={"detail": "This could not be recorded in the audit log, so it was not allowed."},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(_: Request, __: RequestValidationError) -> JSONResponse:
    """Never echo the submitted values, which can include a password."""
    return JSONResponse(
        {"detail": "The request was not valid."},
        status_code=422,
        headers={"Cache-Control": "no-store"},
    )


app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(patients_router, prefix=settings.api_prefix)
app.include_router(flags_router, prefix=settings.api_prefix)
app.include_router(findings_router, prefix=settings.api_prefix)
app.include_router(questions_router, prefix=settings.api_prefix)
app.include_router(alerts_router, prefix=settings.api_prefix)
app.include_router(appointments_router, prefix=settings.api_prefix)


@app.get("/healthz", include_in_schema=False)
def liveness() -> dict[str, str]:
    """Basic process liveness check; it does not call external services."""
    return {"status": "ok"}
