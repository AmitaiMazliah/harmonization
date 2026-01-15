"""FastAPI application for harmonization workflow service."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)

from routers import convert_router, harmonization_router
from temporal import close_temporal_client, init_temporal_client


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage application lifespan events."""
    # Startup
    await init_temporal_client()
    yield
    # Shutdown
    await close_temporal_client()


app = FastAPI(
    title="Harmonization Workflow Service",
    description="Service for managing harmonization workflows",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(harmonization_router)
app.include_router(convert_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}
