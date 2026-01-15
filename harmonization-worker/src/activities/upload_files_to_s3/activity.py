"""Upload files to S3 activity implementation."""

import asyncio
import logging
import os
from pathlib import Path

import aioboto3
from temporalio import activity

from activities.common.models import FileEntry, Manifest
from activities.upload_files_to_s3.models import (
    UploadFilesToS3Input,
    UploadFilesToS3Output,
)

logger = logging.getLogger(__name__)

# S3 configuration
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL")  # For local testing with LocalStack
S3_BUCKET = os.getenv("S3_BUCKET", "harmonization")


def _get_s3_session():
    """Get aioboto3 session."""
    return aioboto3.Session()


async def _upload_files_to_s3_impl(manifest_path: str) -> str:
    """Core implementation for uploading files to S3.

    Args:
        manifest_path: Path to the manifest file.

    Returns:
        Path to the updated manifest file with S3 paths.
    """
    logger.info(f"Starting upload files to S3 with manifest: {manifest_path}, bucket: {S3_BUCKET}")

    # Read the manifest file
    manifest_file = Path(manifest_path)
    if not manifest_file.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")

    manifest = Manifest.model_validate_json(manifest_file.read_text())
    logger.info(f"Loaded manifest for conversion {manifest.conversion_id} with {len(manifest.files)} files")

    session = _get_s3_session()

    # Build the S3 prefix path
    s3_prefix = f"{manifest.conversion_id}"

    # Upload each file to S3 and update the manifest
    updated_files: list[FileEntry] = []

    client_kwargs = {}
    if S3_ENDPOINT_URL:
        # LocalStack/MinIO - use dummy credentials
        client_kwargs["endpoint_url"] = S3_ENDPOINT_URL

    async with session.client("s3", **client_kwargs) as s3_client:
        for file_entry in manifest.files:
            source_path = Path(file_entry.path)

            if not source_path.exists():
                logger.warning(f"Source file not found, skipping: {source_path}")
                continue

            # Build S3 key
            s3_key = f"{s3_prefix}/harmonized-files/{file_entry.filename}"

            # Upload file to S3
            await s3_client.upload_file(
                str(source_path),
                S3_BUCKET,
                s3_key,
                ExtraArgs={"ContentType": file_entry.content_type},
            )

            s3_path = f"s3://{S3_BUCKET}/{s3_key}"

            # Create updated file entry with S3 path
            updated_files.append(
                FileEntry(
                    filename=file_entry.filename,
                    path=s3_path,
                    content_type=file_entry.content_type,
                    size=file_entry.size,
                )
            )

            logger.info(f"Uploaded {file_entry.filename} to {s3_path}")

        # Create updated manifest with S3 paths
        updated_manifest = Manifest(
            conversion_id=manifest.conversion_id,
            created_at=manifest.created_at,
            files=updated_files,
        )

        # Save updated manifest locally (in same directory as original)
        output_manifest_path = manifest_file.parent / "manifest_s3.json"
        output_manifest_path.write_text(updated_manifest.model_dump_json(by_alias=True, indent=2))

        # Also upload manifest to S3
        manifest_s3_key = f"{s3_prefix}/manifest.json"
        await s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=manifest_s3_key,
            Body=updated_manifest.model_dump_json(by_alias=True, indent=2),
            ContentType="application/json",
        )

        logger.info(f"Created updated manifest at {output_manifest_path} and uploaded to s3://{S3_BUCKET}/{manifest_s3_key}")

    return str(output_manifest_path)


@activity.defn
async def upload_files_to_s3(input: UploadFilesToS3Input) -> UploadFilesToS3Output:
    """Upload files from the manifest to S3.

    This activity reads the manifest file, uploads all referenced files
    to S3, and creates a new manifest with S3 paths.

    Args:
        input: The activity input containing the manifest path.

    Returns:
        UploadFilesToS3Output with path to the updated manifest.
    """
    result_path = await _upload_files_to_s3_impl(input.manifest_path)
    return UploadFilesToS3Output(manifest_path=result_path)


if __name__ == "__main__":
    import sys
    from logger import setup_logging

    setup_logging()

    if len(sys.argv) < 2:
        print("Usage: python -m activities.upload_files_to_s3.activity <manifest_path>")
        print(f"Bucket: {S3_BUCKET} (set S3_BUCKET env var to change)")
        print(f"Endpoint: {S3_ENDPOINT_URL or 'AWS default'} (set S3_ENDPOINT_URL for LocalStack)")
        print("Example: python -m activities.upload_files_to_s3.activity .shared-data/abc123/manifest.json")
        sys.exit(1)

    manifest_path = sys.argv[1]

    result = asyncio.run(_upload_files_to_s3_impl(manifest_path))
    print(f"\n✅ Done! Updated manifest at: {result}")
