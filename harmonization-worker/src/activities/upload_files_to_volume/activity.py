"""Upload files to volume activity implementation."""

import logging
import os
from pathlib import Path

from temporalio import activity

from activities.common.models import FileEntry, Manifest
from activities.upload_files_to_volume.models import (
    UploadFilesToVolumeInput,
    UploadFilesToVolumeOutput,
)
from services.s3 import get_s3_client_kwargs, get_s3_session, is_s3_path, parse_s3_path

logger = logging.getLogger(__name__)

# Shared volume path - will be mounted in k8s, defaults to local .shared-data for development
SHARED_VOLUME_PATH = Path(os.getenv("SHARED_VOLUME_PATH", ".shared-data"))


async def _read_manifest_from_s3(s3_path: str) -> str:
    """Read manifest content from S3."""
    bucket, key = parse_s3_path(s3_path)
    session = get_s3_session()
    client_kwargs = get_s3_client_kwargs()

    async with session.client("s3", **client_kwargs) as s3_client:
        response = await s3_client.get_object(Bucket=bucket, Key=key)
        content = await response["Body"].read()
        return content.decode("utf-8")


async def _download_file_from_s3(s3_path: str, dest_path: Path) -> None:
    """Download a file from S3 to local path."""
    bucket, key = parse_s3_path(s3_path)
    session = get_s3_session()
    client_kwargs = get_s3_client_kwargs()

    async with session.client("s3", **client_kwargs) as s3_client:
        response = await s3_client.get_object(Bucket=bucket, Key=key)
        content = await response["Body"].read()
        dest_path.write_bytes(content)


async def _upload_files_to_volume_impl(manifest_path: str) -> str:
    """Core implementation for uploading files to volume.

    Args:
        manifest_path: Path to the manifest file (local path or s3:// path).

    Returns:
        Path to the updated manifest file on the shared volume.
    """
    logger.info(f"Starting upload files to volume with manifest: {manifest_path}")

    # Read manifest - handle both local and S3 paths
    if is_s3_path(manifest_path):
        logger.info(f"Reading manifest from S3: {manifest_path}")
        manifest_content = await _read_manifest_from_s3(manifest_path)
        manifest = Manifest.model_validate_json(manifest_content)
    else:
        manifest_file = Path(manifest_path)
        if not manifest_file.exists():
            raise FileNotFoundError(f"Manifest file not found: {manifest_path}")
        manifest = Manifest.model_validate_json(manifest_file.read_text())

    logger.info(f"Loaded manifest for conversion {manifest.conversion_id} with {len(manifest.files)} files")

    # Create the destination directory on the shared volume
    volume_base_path = SHARED_VOLUME_PATH / manifest.conversion_id
    volume_files_path = volume_base_path / "files"
    volume_files_path.mkdir(parents=True, exist_ok=True)

    # Copy each file to the shared volume and update the manifest
    updated_files: list[FileEntry] = []

    for file_entry in manifest.files:
        dest_path = volume_files_path / file_entry.filename

        if is_s3_path(file_entry.path):
            # Download from S3
            logger.info(f"Downloading {file_entry.filename} from S3: {file_entry.path}")
            await _download_file_from_s3(file_entry.path, dest_path)
        else:
            # Copy from local path
            source_path = Path(file_entry.path)
            if not source_path.exists():
                logger.warning(f"Source file not found, skipping: {source_path}")
                continue
            import shutil
            shutil.copy2(source_path, dest_path)

        # Create updated file entry with new path
        updated_files.append(
            FileEntry(
                filename=file_entry.filename,
                path=str(dest_path),
                content_type=file_entry.content_type,
                size=file_entry.size,
            )
        )

        logger.info(f"Copied {file_entry.filename} to {dest_path}")

    # Create updated manifest with new file paths
    updated_manifest = Manifest(
        conversion_id=manifest.conversion_id,
        created_at=manifest.created_at,
        files=updated_files,
    )

    # Save updated manifest to shared volume
    volume_manifest_path = volume_base_path / "manifest.json"
    volume_manifest_path.write_text(updated_manifest.model_dump_json(by_alias=True, indent=2))

    logger.info(f"Created updated manifest at {volume_manifest_path}")

    return str(volume_manifest_path)


@activity.defn
async def upload_files_to_volume(input: UploadFilesToVolumeInput) -> UploadFilesToVolumeOutput:
    """Upload files from the manifest to a shared volume.

    This activity reads the manifest file (from local path or S3), downloads
    all referenced files to a shared volume, and creates a new manifest with
    updated file paths.

    Args:
        input: The activity input containing the manifest path.

    Returns:
        UploadFilesToVolumeOutput with path to the updated manifest.
    """
    result_path = await _upload_files_to_volume_impl(input.manifest_path)
    return UploadFilesToVolumeOutput(manifest_path=result_path)


if __name__ == "__main__":
    import asyncio
    import sys

    from logger import setup_logging

    setup_logging()

    if len(sys.argv) < 2:
        print("Usage: python -m activities.upload_files_to_volume.activity <manifest_path>")
        print("Example (local): python -m activities.upload_files_to_volume.activity .data/abc123/manifest.json")
        print("Example (S3): python -m activities.upload_files_to_volume.activity s3://harmonization/abc123/manifest.json")
        sys.exit(1)

    manifest_path = sys.argv[1]
    result = asyncio.run(_upload_files_to_volume_impl(manifest_path))
    print(f"\n✅ Done! Updated manifest at: {result}")
