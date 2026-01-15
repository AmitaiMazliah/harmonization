from typing import Any

from fastapi import APIRouter, Request, Response
from temporalio.api.workflowservice.v1 import GetSystemInfoRequest
from temporalio.client import Client

router = APIRouter()


@router.get(
    "/health",
    summary="Health check endpoint",
    description="Use this endpoint to check if the API is up and running",
    responses={
        200: {"description": "API is healthy and operational"},
        503: {"description": "Service unavailable - Temporal client not connected"},
    },
)
async def health_check(request: Request, response: Response) -> dict[str, Any]:
    """
    Health check endpoint that verifies:
    - API service is running
    - Temporal client connection is active

    Returns 200 if healthy, 503 if degraded
    """
    health_status: dict[str, Any] = {
        "status": "healthy",
        "services": {
            "api": "up",
            "temporal": "unknown",
        },
    }

    # Check Temporal client connection
    temporal_client: Client | None = getattr(request.app.state, "temporal_client", None)

    if temporal_client is None:
        health_status["status"] = "degraded"
        health_status["services"]["temporal"] = "not_connected"
    else:
        try:
            # Test the connection by checking the workflow service
            system_info = await temporal_client.workflow_service.get_system_info(
                GetSystemInfoRequest()
            )
            health_status["services"]["temporal"] = "connected"
            health_status["services"][
                "temporal_server_version"
            ] = system_info.server_version
        except Exception as e:
            health_status["status"] = "degraded"
            health_status["services"]["temporal"] = f"error: {str(e)}"

    # Set appropriate status code
    if health_status["status"] == "degraded":
        response.status_code = 503

    return health_status
