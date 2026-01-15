"""Models for upload files to volume activity."""

from pydantic import BaseModel, Field

class UploadFilesToVolumeInput(BaseModel):
    """Input for upload files to volume activity."""

    manifest_path: str = Field(..., description="Path to the manifest file")


class UploadFilesToVolumeOutput(BaseModel):
    """Output for upload files to volume activity."""

    manifest_path: str = Field(..., description="Path to the updated manifest file on the shared volume")
