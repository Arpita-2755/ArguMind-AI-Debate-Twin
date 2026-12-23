"""
ArguMind API.

Run locally:  uvicorn app.main:app --reload
Docs:         http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.observability import RequestLogMiddleware, configure_logging
from app.routers import auth, debates, profile
from app.settings import API_PREFIX, CORS_ORIGINS, JWT_SECRET_IS_EPHEMERAL
from db.database import engine
from db.repositories.debate_repository import DebateRepository


configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):

    if JWT_SECRET_IS_EPHEMERAL:
        print(
            "WARNING: JWT_SECRET_KEY is not set; using a random key. "
            "Tokens will stop working when the server restarts."
        )

    # Jobs run in this process, so any marked as running are orphans.
    recovered = DebateRepository.recover_interrupted()

    if recovered:
        print(f"Recovered {recovered} debate(s) interrupted by a restart.")

    yield


def create_app() -> FastAPI:

    app = FastAPI(
        title="ArguMind API",
        description=(
            "Debate an AI opponent that fact-checks your claims, argues "
            "from evidence, and learns how you reason."
        ),
        version="0.4.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID"],
    )

    app.add_middleware(RequestLogMiddleware)

    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(debates.router, prefix=API_PREFIX)
    app.include_router(profile.router, prefix=API_PREFIX)

    @app.get("/health/live", tags=["health"])
    def live() -> dict:
        """
        Process is up. No database call, so frequent platform health
        checks don't keep a scale-to-zero database (Neon) awake.
        """

        return {"status": "ok"}

    @app.get("/health", tags=["health"])
    def health() -> dict:
        """Liveness plus a database round trip."""

        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {"status": "ok", "database": "ok"}

    return app


app = create_app()
