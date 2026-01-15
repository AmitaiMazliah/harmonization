import logging
from typing import List, Optional, Set
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, wait, ALL_COMPLETED, Future

from harmonization.activities.common.models import (
    FileStagingResult,
    FilesDownloadResult,
    PartitionsHudloMetadata,
    S3UdloFile,
    UdloHudloMapping,
)
from harmonization.activities.common.services.s3_service import S3Credentials, S3Service
from harmonization.activities.common.services.sfdrive_service import SFDriveService
from harmonization.config import app_config
from harmonization.utils.threading_utils import submit_with_context


logger = logging.getLogger(__name__)


class DownloadService:
    """Service for downloading files from various sources"""

    @staticmethod
    def download_udlo_files(
        files: List[S3UdloFile],
        udlo_files_path: str,
        input_path: Path,
        tenant_id: str,
    ) -> None:
        """Download input files for a harmonization step.

        Args:
            files: List of files to download
            udlo_files_path: Path to the UDLO files
            input_path: Local path where files should be downloaded
            tenant_id: Tenant ID

        Returns:
            None
        """
        # Download files for step
        try:
            files_download_result = DownloadService._download_udlo_files_internal(
                files,
                udlo_files_path.rstrip("/"),
                tenant_id,
                input_path,
            )
        except Exception as e:
            logger.error(f"Exception during file download: {e}", exc_info=True)
            files_download_result = FilesDownloadResult(
                overall_success=False,
                error_message=f"Exception during file download: {str(e)}",
                downloaded_files=[],
            )

        if not files_download_result.overall_success:
            logger.error("Files download failed. Aborting processing.")
            raise RuntimeError(
                f"Files download failed: {files_download_result.error_message}"
            )

    @staticmethod
    def download_hudlo_files(
        hudlo_files_mapping: UdloHudloMapping,
    ) -> None:
        """
        Download HUDLO files from S3 in parallel using ThreadPoolExecutor

        Args:
            hudlo_files_mapping: Dict mapping udlo_id to list of HUDLO metadata files
        """
        # Flatten the mapping to a list of (udlo_id, hudlo_file) tuples
        download_tasks = [
            hudlo_file
            for hudlo_files in hudlo_files_mapping.values()
            for hudlo_file in hudlo_files
        ]

        if not download_tasks:
            logger.info("No HUDLO files to download")
            return

        logger.info(
            f"Downloading {len(download_tasks)} HUDLO files in parallel with {app_config.activities.pdf_normalization.io_max_workers} workers"
        )

        with ThreadPoolExecutor(
            max_workers=app_config.activities.pdf_normalization.io_max_workers
        ) as executor:
            # Submit all download tasks
            futures = {
                submit_with_context(
                    executor,
                    DownloadService._download_single_hudlo_file,
                    hudlo_file,
                ): hudlo_file
                for hudlo_file in download_tasks
            }

            # Wait for all downloads to complete
            done, not_done = wait(
                futures.keys(),
                timeout=app_config.s3.operation_timeout,
                return_when=ALL_COMPLETED,
            )

            # Process completed downloads
            errors = []
            for future in done:
                hudlo_file = futures[future]
                try:
                    future.result()
                except Exception as e:
                    logger.error(
                        f"Error downloading HUDLO file for udlo_id={hudlo_file.udlo_id} from {hudlo_file.resolved_file_path}: {e}",
                        exc_info=True,
                    )
                    errors.append((hudlo_file, e))

            # Handle timeout cases
            if not_done:
                logger.warning(
                    f"Timeout waiting for {len(not_done)} HUDLO downloads to complete"
                )
                for future in not_done:
                    future.cancel()
                    hudlo_file = futures[future]
                    errors.append(
                        (hudlo_file, TimeoutError("Download operation timed out"))
                    )

            if errors:
                error_msg = "\n".join(
                    [f"{f.resolved_file_path}: {e}" for f, e in errors]
                )
                raise FileNotFoundError(
                    f"Failed to download {len(errors)} files:\n{error_msg}"
                )

    @staticmethod
    def _download_single_hudlo_file(
        hudlo_file: PartitionsHudloMetadata,
    ) -> None:
        """
        Download a single HUDLO file from S3

        Args:
            hudlo_file: The HUDLO metadata containing file paths

        Raises:
            FileNotFoundError: If the download fails or file doesn't exist after download
        """
        logger.info(
            f"Downloading HUDLO file for udlo_id={hudlo_file.udlo_id} from {hudlo_file.resolved_file_path}"
        )
        hudlo_file.local_file_path.parent.mkdir(parents=True, exist_ok=True)
        hudlo_file.resolved_file_path.download_to(hudlo_file.local_file_path)
        if not hudlo_file.local_file_path.exists():
            raise FileNotFoundError(
                f"Failed to download file from {hudlo_file.resolved_file_path}"
            )

    @staticmethod
    def _download_udlo_files_internal(
        udlo_files: List[S3UdloFile],
        s3_base_path: str,
        tenant_id: str,
        local_download_path: Path,
    ) -> FilesDownloadResult:
        """
        Download UDLO files from S3 in parallel (internal implementation)

        Args:
            udlo_files: List of UDLO files to download
            s3_base_path: Base S3 path where files are stored
            local_download_path: Local directory path where files should be downloaded.

        Returns:
            FilesDownloadResult: Results of the download operation
        """
        s3_credentials = SFDriveService.get_s3_credentials_for_path(
            s3_base_path, tenant_id
        )
        logger.info("Downloading UDLO files from S3")

        def process_completed_futures(
            done_futures: Set[Future],
        ) -> List[FileStagingResult]:
            """Process completed futures and return list of results."""
            results = []
            for future in done_futures:
                udlo_file = future_to_file[future]
                try:
                    download_result = future.result()
                    results.append(download_result)
                except Exception as e:
                    logger.error(f"Error getting download result: {str(e)}")
                    results.append(
                        FileStagingResult(
                            s3_key=f"{s3_base_path}/{udlo_file.file_name}",
                            local_path=local_download_path / udlo_file.file_name,
                            success=False,
                            error_message=f"Error getting download result: {str(e)}",
                        )
                    )
            return results

        def handle_timeout_futures(not_done: Set[Future]) -> List[FileStagingResult]:
            """Handle futures that didn't complete due to timeout."""
            logger.warning(f"Timeout waiting for {len(not_done)} downloads to complete")
            timeout_results = []

            for future in not_done:
                future.cancel()
                udlo_file = future_to_file[future]
                timeout_results.append(
                    FileStagingResult(
                        s3_key=f"{s3_base_path}/{udlo_file.file_name}",
                        local_path=local_download_path / udlo_file.file_name,
                        success=False,
                        error_message="Operation timed out",
                    )
                )
            return timeout_results

        executor = ThreadPoolExecutor(
            max_workers=app_config.activities.pdf_normalization.io_max_workers
        )
        try:
            # Create a dictionary to map futures to their corresponding files
            future_to_file = {
                submit_with_context(
                    executor,
                    DownloadService._download_single_udlo_file,
                    udlo_file,
                    s3_base_path,
                    local_download_path,
                    s3_credentials,
                ): udlo_file
                for udlo_file in udlo_files
            }

            # Wait for all futures to complete or timeout
            done, not_done = wait(
                future_to_file.keys(),
                timeout=app_config.s3.operation_timeout,
                return_when=ALL_COMPLETED,
            )

            # Process completed futures
            download_results = process_completed_futures(done)

            # Handle incomplete futures
            if not_done:
                download_results.extend(handle_timeout_futures(not_done))

        finally:
            # Shutdown the executor without waiting for pending tasks
            executor.shutdown(wait=False)

        # Determine overall success based on results
        overall_success = all(result.success for result in download_results)

        return FilesDownloadResult(
            overall_success=overall_success,
            error_message=None
            if overall_success
            else "Failed to download one or more files",
            downloaded_files=download_results,
        )

    @staticmethod
    def _download_single_udlo_file(
        udlo_file: S3UdloFile,
        s3_base_path: str,
        local_download_path: Path,
        s3_credentials: Optional[S3Credentials] = None,
    ) -> FileStagingResult:
        """
        Download a single UDLO file from S3

        Args:
            udlo_file: The file to download
            s3_base_path: The base S3 path where files are stored
            local_download_path: Local directory path where files should be downloaded
            s3_credentials: S3 credentials to use

        Returns:
            FileStagingResult: Result of the download operation
        """
        s3_file_path = f"{s3_base_path}/{udlo_file.file_name}"

        local_file_path = local_download_path / udlo_file.file_name

        logger.info(f"Downloading file {s3_file_path} to {local_file_path}")

        try:
            downloaded_path = S3Service.download_file(
                s3_file_path, local_file_path, s3_credentials
            )
            success = downloaded_path is not None
            error_message = None if success else f"Failed to download {s3_file_path}"

            return FileStagingResult(
                s3_key=s3_file_path,
                local_path=local_file_path,
                success=success,
                error_message=error_message,
            )
        except Exception as e:
            error_message = f"Error downloading {s3_file_path}: {str(e)}"
            logger.error(error_message)

            return FileStagingResult(
                s3_key=s3_file_path,
                local_path=local_file_path,
                success=False,
                error_message=error_message,
            )
