"""Setora API: one FastAPI application, organised into routers."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.database import get_session_factory
from app.errors import install_error_handlers
from app.routers import audit, auth, borrower, investor, matching, meta
from app.services import audit_worker
from app.services.chain import build_chain_client
from app.services.risk_model import ModelUnavailable, RiskModel

logger = logging.getLogger("setora")

DESCRIPTION = """
Academic peer-to-peer lending **prototype**. Everything here is simulated:
no real money, no real lending, no payments.

* **Authentication**: log in with `POST /api/auth/login`. The browser gets an HttpOnly
  cookie; in this page click *Authorize* and paste the `access_token` from the response.
* **Money** is always whole paise (Rs 1 = 100 paise).
* **Errors** always look like `{"error": {"code", "message", "details"}}`.
"""


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()

    # Risk model: loaded once. If it cannot be loaded the API still starts, and
    # assessment requests return a controlled 503 instead of a made-up number.
    try:
        app.state.risk_model = RiskModel.load(settings.model_artifact_path, settings.model_card_path)
    except ModelUnavailable as exc:
        logger.error("Risk model unavailable: %s", exc)
        app.state.risk_model = None

    app.state.chain = build_chain_client(settings)

    worker_task = None
    app.state.audit_worker_running = False
    if settings.audit_worker_enabled and app.state.chain is not None:
        worker_task = asyncio.create_task(
            audit_worker.run_forever(get_session_factory(), app.state.chain, settings)
        )
        app.state.audit_worker_running = True
    try:
        yield
    finally:
        if worker_task is not None:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    app = FastAPI(
        title="Setora API",
        summary="Hybrid Algorithmic P2P Credit & Liquidity Engine (academic prototype)",
        description=DESCRIPTION,
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )
    install_error_handlers(app)
    for module in (meta, auth, borrower, investor, matching, audit):
        app.include_router(module.router)
    return app


app = create_app()
