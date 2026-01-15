"""Models for normalize PDF activity."""

from pydantic import BaseModel, Field


class NormalizePdfInput(BaseModel):
    """Input for normalize PDF activity."""

    manifest_path: str = Field(..., description="Path to the manifest file")


class NormalizePdfOutput(BaseModel):
    """Output for normalize PDF activity."""

    manifest_path: str = Field(..., description="Path to the updated manifest file")
