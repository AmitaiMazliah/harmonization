"""Request and response models for the workflow service."""

from datetime import datetime

from pydantic import BaseModel, Field


class Tenant(BaseModel):
    """Tenant information."""

    id: str = Field(..., description="Tenant identifier")
    core_id: str = Field(..., alias="coreId", description="Core tenant identifier")


class StartWorkflowRequest(BaseModel):
    """Request model for starting a harmonization workflow."""

    tenant: Tenant
    data_stream_name: str = Field(..., alias="dataStreamName", description="Name of the data stream")
    data_stream_id_string: str = Field(..., alias="dataStreamIdString", description="Data stream UUID")
    data_stream_job_id: str = Field(..., alias="dataStreamJobId", description="Data stream job UUID")
    table_name: str = Field(..., alias="tableName", description="Target table name")
    start_time: datetime = Field(..., alias="startTime", description="Workflow start time")
    end_time: datetime = Field(..., alias="endTime", description="Workflow end time")

    model_config = {"populate_by_name": True}


class StartWorkflowResponse(BaseModel):
    """Response model for workflow start."""

    status: str = Field(..., description="Status of the workflow initiation")
    workflow_id: str = Field(..., alias="workflowId", description="Unique workflow identifier")
    message: str = Field(..., description="Status message")

    model_config = {"populate_by_name": True, "by_alias": True}


class FileEntry(BaseModel):
    """Entry for a file in the manifest."""

    filename: str = Field(..., description="Original filename")
    path: str = Field(..., description="Path to the file in storage")
    content_type: str = Field(..., alias="contentType", description="MIME type of the file")
    size: int = Field(..., description="File size in bytes")

    model_config = {"populate_by_name": True, "by_alias": True}


class Manifest(BaseModel):
    """Manifest containing list of files to process."""

    conversion_id: str = Field(..., alias="conversionId", description="Unique conversion identifier")
    created_at: datetime = Field(..., alias="createdAt", description="Manifest creation timestamp")
    files: list[FileEntry] = Field(..., description="List of files to process")

    model_config = {"populate_by_name": True, "by_alias": True}


class ConvertResponse(BaseModel):
    """Response model for file conversion."""

    status: str = Field(..., description="Status of the conversion")
    conversion_id: str = Field(..., alias="conversionId", description="Unique conversion identifier")
    manifest_path: str = Field(..., alias="manifestPath", description="Path to the manifest file")
    file_count: int = Field(..., alias="fileCount", description="Number of files to process")
    message: str = Field(..., description="Status message")

    model_config = {"populate_by_name": True, "by_alias": True}
