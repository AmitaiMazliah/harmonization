"""Harmonization workflow endpoints."""

import uuid

from fastapi import APIRouter

from models import StartWorkflowRequest, StartWorkflowResponse

router = APIRouter(prefix="/api/harmonization", tags=["harmonization"])


@router.post("/start-workflow", response_model=StartWorkflowResponse)
async def start_workflow(request: StartWorkflowRequest) -> StartWorkflowResponse:
    """Start a new harmonization workflow.

    Args:
        request: The workflow start request containing tenant and data stream information.

    Returns:
        StartWorkflowResponse with workflow ID and status.
    """
    workflow_id = str(uuid.uuid4())

    # TODO: Implement actual workflow logic here
    # For now, just acknowledge the request

    return StartWorkflowResponse(
        status="accepted",
        workflow_id=workflow_id,
        message=f"Workflow started for tenant {request.tenant.id} and data stream {request.data_stream_name}",
    )
