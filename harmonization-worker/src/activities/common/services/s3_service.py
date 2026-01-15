import logging
import os
from cloudpathlib import S3Path, S3Client
from cloudpathlib.exceptions import CloudPathException
from typing import Any, Optional, Tuple, Type
from pathlib import Path
from pydantic import BaseModel
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    RetryError,
    stop_after_delay,
)
from harmonization.activities.pdf_normalization.utils.file_utils import get_mime_type
from harmonization.config import app_config


logger = logging.getLogger(__name__)


class S3Credentials(BaseModel):
    """Represents temporary S3 credentials"""

    access_key_id: str
    secret_access_key: str
    session_token: str
    region: str
    fully_qualified_location: str  # S3 path


RETRYABLE_EXCEPTIONS: Tuple[Type[Exception], ...] = (CloudPathException,)


class S3Service:
    """
    A service class for handling S3 operations using cloudpathlib.
    """

    @staticmethod
    @retry(
        stop=(
            stop_after_attempt(app_config.s3.max_retries)
            | stop_after_delay(app_config.s3.operation_timeout)
        ),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        before_sleep=lambda retry_state: logger.warning(
            f"Retrying S3 upload (attempt {retry_state.attempt_number}/{app_config.s3.max_retries})"
        ),
    )
    def _upload(cloud_path: S3Path, local_path: Path, force: bool = True) -> S3Path:
        return cloud_path.upload_from(local_path, force_overwrite_to_cloud=force)

    @staticmethod
    @retry(
        stop=(
            stop_after_attempt(app_config.s3.max_retries)
            | stop_after_delay(app_config.s3.operation_timeout)
        ),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        before_sleep=lambda retry_state: logger.warning(
            f"Retrying S3 download (attempt {retry_state.attempt_number}/{app_config.s3.max_retries})"
        ),
    )
    def _download(cloud_path: S3Path, local_path: Path) -> Path:
        return cloud_path.download_to(local_path)

    @staticmethod
    def extension_mime_type_guesser(filename: Any) -> Any:
        extension = os.path.splitext(filename)[1]
        if not extension:
            # if we dont have a file extension at this stage we can assume
            # it is the original udlo file which is a pdf
            logger.info(f"No extension found for file {filename}, assuming it is a PDF")
            return ("application/pdf", None)
        mime_type = get_mime_type(filename)
        logger.info(f"Mime type for file {filename} is {mime_type}")
        return (mime_type, None)

    @staticmethod
    def get_s3_client(credentials: Optional[S3Credentials] = None) -> S3Client:
        """
        Get a cloudpathlib S3Client.

        Args:
            credentials: Optional S3 credentials to use

        Returns:
            S3Client: cloudpathlib S3 client
        """
        if credentials:
            # Note: S3Client doesn't use region directly,
            # boto3 session will pick it up from environment or config
            return S3Client(
                aws_access_key_id=credentials.access_key_id,
                aws_secret_access_key=credentials.secret_access_key,
                aws_session_token=credentials.session_token,
                endpoint_url=app_config.s3.endpoint,
                content_type_method=S3Service.extension_mime_type_guesser,
            )
        else:
            return S3Client(
                endpoint_url=app_config.s3.endpoint,
                aws_access_key_id=app_config.aws.access_key_id,
                aws_secret_access_key=app_config.aws.secret_access_key,
                aws_session_token=app_config.aws.session_token,
                content_type_method=S3Service.extension_mime_type_guesser,
            )

    @staticmethod
    def upload_file(
        local_path: Path,
        s3_uri: str,
        credentials: Optional[S3Credentials] = None,
    ) -> Optional[str]:
        """
        Upload a file to S3 with retry logic for CloudPathException and boto ClientError.

        Args:
            local_path (Path): Path to the local file
            s3_uri (str): S3 URI where the file should be uploaded
            force (bool): Whether to force overwrite if file already exists
            credentials (Optional[S3Credentials]): S3 credentials to use

        Returns:
            Optional[str]: S3 URI of the uploaded file if successful, None otherwise
        """
        try:
            cloud_path = S3Path(s3_uri, client=S3Service.get_s3_client(credentials))

            # Execute upload with retry
            uploaded_path = S3Service._upload(cloud_path, local_path)
            logger.info(f"Uploaded file to {uploaded_path} successfully")
            return str(uploaded_path)
        except RetryError as e:
            logger.error(
                f"Failed to upload file after all retries: {e.last_attempt.exception()}"
            )
            return None
        except Exception as e:
            logger.error(f"Unexpected error uploading file to S3", exc_info=e)
            return None

    @staticmethod
    def download_file(
        s3_uri: str,
        local_path: Path,
        credentials: Optional[S3Credentials] = None,
    ) -> Optional[Path]:
        """
        Download a file from S3 with retry logic for CloudPathException and boto ClientError.

        Args:
            s3_uri (str): S3 URI of the file to download
            local_path (Path): Local path where the file should be downloaded
            credentials (Optional[S3Credentials]): S3 credentials to use

        Returns:
            Optional[Path]: Path to the downloaded file if successful, None otherwise
        """
        try:
            logger.info(f"Downloading file from {s3_uri} to {local_path}")
            cloud_path = S3Path(s3_uri, client=S3Service.get_s3_client(credentials))
            if not cloud_path.is_file():
                logger.warning(f"S3 path is not a file: {s3_uri}, skipping download")
                return None

            if not local_path.parent.exists():
                local_path.parent.mkdir(parents=True, exist_ok=True)

            # Execute download with retry
            downloaded_path = S3Service._download(cloud_path, local_path)
            logger.info(f"Downloaded file to {downloaded_path} successfully")
            return downloaded_path
        except RetryError as e:
            logger.error(
                f"Failed to download file after all retries: {e.last_attempt.exception()}"
            )
            return None
        except Exception as e:
            logger.warning(f"Error downloading file from S3", exc_info=e)
            return None

    @staticmethod
    def download_directory(
        s3_dir_uri: str,
        local_dir: Path,
        credentials: Optional[S3Credentials] = None,
    ) -> Optional[int]:
        """
        Download all files from an S3 directory with retry logic for CloudPathException and boto ClientError.

        Args:
            s3_dir_uri (str): S3 URI of the directory to download
            local_dir (Path): Local directory where files should be downloaded
            credentials (Optional[S3Credentials]): S3 credentials to use

        Returns:
            Optional[int]: Number of files downloaded if successful, None otherwise
        """
        try:
            s3_dir_path = S3Path(
                s3_dir_uri, client=S3Service.get_s3_client(credentials)
            )

            logger.info(f"Downloading directory from {s3_dir_uri} to {local_dir}")

            if not local_dir.exists():
                local_dir.mkdir(parents=True, exist_ok=True)

            # Check if S3 path exists
            if not s3_dir_path.exists():
                logger.warning(f"S3 directory does not exist: {s3_dir_uri}")
                return 0

            # Check if S3 path is a directory
            if not s3_dir_path.is_dir():
                logger.warning(f"S3 path is not a directory: {s3_dir_uri}")
                return 0

            # Execute download with retry - reuse the same _download method for directories
            downloaded_path = S3Service._download(s3_dir_path, local_dir)

            # Count downloaded files for return value
            file_count = sum(1 for f in downloaded_path.rglob("*") if f.is_file())
            logger.info(
                f"Downloaded {file_count} files from {s3_dir_uri} to {local_dir}"
            )
            return file_count
        except RetryError as e:
            logger.error(
                f"Failed to download directory after all retries: {e.last_attempt.exception()}"
            )
            return None
        except Exception as e:
            logger.warning(f"Error downloading directory from S3", exc_info=e)
            return None
