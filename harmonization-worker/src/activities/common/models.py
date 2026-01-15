"""Common models shared across activities."""

from datetime import datetime
from pydantic import BaseModel, Field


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
