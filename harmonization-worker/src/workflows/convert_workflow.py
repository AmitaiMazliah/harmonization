"""Convert workflow for file processing."""

from dataclasses import dataclass
from datetime import timedelta

from temporalio import workflow


@dataclass
class UploadFilesToVolumeInput:
    """Input for upload files to volume activity."""

    manifest_path: str


@dataclass
class UploadFilesToS3Input:
    """Input for upload files to S3 activity."""

    manifest_path: str


@workflow.defn
class ConvertWorkflow:
    """Workflow for converting files."""

    @workflow.run
    async def run(self, manifest_path: str) -> str:
        """Run the convert workflow.

        Args:
            manifest_path: Path to the manifest file containing list of files to process.

        Returns:
            A message indicating the workflow completed.
        """
        workflow.logger.info(f"Starting convert workflow with manifest: {manifest_path}")

        # Step 1: Upload files to shared volume
        upload_result: dict = await workflow.execute_activity(
            "upload_files_to_volume",
            UploadFilesToVolumeInput(manifest_path=manifest_path),
            start_to_close_timeout=timedelta(minutes=10),
        )

        # The result is the path to the updated manifest on the shared volume
        volume_manifest_path = upload_result["manifest_path"]
        workflow.logger.info(f"Files uploaded to volume, manifest at: {volume_manifest_path}")

        # Step 2: Upload files to S3
        s3_result: dict = await workflow.execute_activity(
            "upload_files_to_s3",
            UploadFilesToS3Input(manifest_path=volume_manifest_path),
            start_to_close_timeout=timedelta(minutes=10),
        )

        s3_manifest_path = s3_result["manifest_path"]
        workflow.logger.info(f"Files uploaded to S3, manifest at: {s3_manifest_path}")

        workflow.logger.info(f"Completed convert workflow for manifest: {manifest_path}")
        return f"Conversion completed. S3 manifest: {s3_manifest_path}"
