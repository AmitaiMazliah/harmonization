"""Models for upload files to S3 activity."""

from pydantic import BaseModel, Field


class UploadFilesToS3Input(BaseModel):
    """Input for upload files to S3 activity."""

    manifest_path: str = Field(..., description="Path to the manifest file")
    prefix: str = Field(default="", description="S3 key prefix")


class UploadFilesToS3Output(BaseModel):
    """Output for upload files to S3 activity."""

    manifest_path: str = Field(..., description="Path to the updated manifest file with S3 paths")
