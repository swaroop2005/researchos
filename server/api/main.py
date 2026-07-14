from contextlib import asynccontextmanager

from fastapi import FastAPI

from server.infra.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title="ResearchOS API", version="0.1.0", lifespan=lifespan)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness endpoint; dependency readiness is added with the M1 services."""
    return {"status": "ok", "service": "researchos-api", "environment": settings.environment}
