from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server.api.routers.sources import router as sources_router
from server.api.routers.claims import router as claims_router
from server.api.routers.stream import router as stream_router
from server.api.routers.graph import router as graph_router
from server.api.routers.hypotheses import router as hypotheses_router
from server.api.routers.plans import router as plans_router
from server.api.routers.replay import router as replay_router
from server.api.routers.projects import router as projects_router
from server.infra.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


app = FastAPI(title="ResearchOS API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["*"], allow_headers=["*"])
app.include_router(sources_router)
app.include_router(claims_router)
app.include_router(stream_router)
app.include_router(graph_router)
app.include_router(hypotheses_router)
app.include_router(plans_router)
app.include_router(replay_router)
app.include_router(projects_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    """Liveness endpoint; dependency readiness is added with the M1 services."""
    return {"status": "ok", "service": "researchos-api", "environment": settings.environment}
