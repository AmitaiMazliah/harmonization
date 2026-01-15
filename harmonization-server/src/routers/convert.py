"""Convert endpoint for file processing."""

import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, UploadFile

from models import ConvertResponse, FileEntry, Manifest
from services.s3 import S3_BUCKET, get_s3_client_kwargs, get_s3_session
from temporal import get_temporal_client

# Task queue must match the worker's task queue
TASK_QUEUE = "python-thread-workers-queue"

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["convert"])


@router.post("/convert", response_model=ConvertResponse)
async def convert_files(files: list[UploadFile]) -> ConvertResponse:
    """Convert uploaded files.

    Args:
        files: List of uploaded files to convert.

    Returns:
        ConvertResponse with conversion status and manifest path.
    """
    conversion_id = str(uuid.uuid4())
    logger.info(f"Starting conversion for {len(files)} files with conversion ID: {conversion_id}")

    session = get_s3_session()
    client_kwargs = get_s3_client_kwargs()

    # Upload files to S3 and build manifest entries
    file_entries: list[FileEntry] = []

    async with session.client("s3", **client_kwargs) as s3_client:
        for file in files:
            filename = file.filename or f"file_{uuid.uuid4()}"
            s3_key = f"{conversion_id}/original-files/{filename}"

            # Read file content
            content = await file.read()
            content_type = file.content_type or "application/octet-stream"

            # Upload to S3
            await s3_client.put_object(
                Bucket=S3_BUCKET,
                Key=s3_key,
                Body=content,
                ContentType=content_type,
            )

            s3_path = f"s3://{S3_BUCKET}/{s3_key}"
            logger.info(f"Uploaded {filename} to {s3_path}")

            file_entries.append(
                FileEntry(
                    filename=filename,
                    path=s3_path,
                    content_type=content_type,
                    size=len(content),
                )
            )

        # Create manifest
        manifest = Manifest(
            conversion_id=conversion_id,
            created_at=datetime.now(timezone.utc),
            files=file_entries,
        )

        # Upload manifest to S3
        manifest_key = f"{conversion_id}/manifest.json"
        manifest_json = json.dumps(manifest.model_dump(by_alias=True), default=str)
        await s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=manifest_key,
            Body=manifest_json,
            ContentType="application/json",
        )

        manifest_path = f"s3://{S3_BUCKET}/{manifest_key}"
        logger.info(f"Uploaded manifest to {manifest_path}")

    # Start the Temporal workflow with manifest path
    client = get_temporal_client()
    logger.info(f"Starting Temporal workflow for conversion {conversion_id} with manifest path: {manifest_path}")
    await client.start_workflow(
        "ConvertWorkflow",  # Workflow name - executed by harmonization-worker
        manifest_path,
        id=f"convert-{conversion_id}",
        task_queue=TASK_QUEUE,
    )

    return ConvertResponse(
        status="accepted",
        conversion_id=conversion_id,
        manifest_path=manifest_path,
        file_count=len(file_entries),
        message=f"{len(file_entries)} file(s) accepted for conversion",
    )
