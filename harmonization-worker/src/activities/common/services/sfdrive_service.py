import logging
import grpc
from typing import Optional, Tuple, List
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    RetryError,
)
from harmonization.activities.common.services.s3_service import S3Credentials
from harmonization.activities.pdf_normalization.codegen import (
    sf_drive_pb2,
    sf_drive_pb2_grpc,
)
from harmonization.config import app_config

logger = logging.getLogger(__name__)


class SFDriveService:
    """
    Service for retrieving S3 credentials from SFDrive.
    This class acts as a gateway to the SFDrive gRPC service.
    """

    _stub = sf_drive_pb2_grpc.SfDriveStub(  # type: ignore
        grpc.insecure_channel(
            f"{app_config.sfdrive.hostname}:{app_config.sfdrive.port}"
        )
    )

    @staticmethod
    def _create_grpc_metadata(tenant_id: str) -> List[Tuple[str, str]]:
        """Create gRPC metadata with tenant ID"""
        return [("ctx-tenant-id", tenant_id)]

    @staticmethod
    def _convert_response_to_credentials(
        response: sf_drive_pb2.SfDriveCredentialsResponse,  # type: ignore
    ) -> S3Credentials:
        """Convert gRPC response to S3Credentials model"""
        return S3Credentials(
            access_key_id=response.temporary_credentials.access_key,
            secret_access_key=response.temporary_credentials.secret_access_key,
            session_token=response.temporary_credentials.session_token,
            region=response.temporary_credentials.region,
            fully_qualified_location=response.fully_qualified_location,
        )

    @classmethod
    def get_s3_credentials_for_path(
        cls,
        fully_qualified_path: str,
        tenant_id: str,
        access_type: sf_drive_pb2.AccessType = sf_drive_pb2.AccessType.READ_ONLY,  # type: ignore
    ) -> Optional[S3Credentials]:
        """
        Get S3 credentials for a fully qualified path from SFDrive service.

        Args:
            fully_qualified_path: Fully qualified S3 path
            access_type: Access type for the credentials (READ_ONLY or READ_WRITE)

        Returns:
            S3 credentials if successful, None otherwise
        """
        if not app_config.s3.use_sfdrive_credentials:
            return None

        try:
            logger.info(f"Getting S3 credentials for path {fully_qualified_path}")

            # Create a request for fully qualified path
            request = sf_drive_pb2.GetSfDriveCredentialsForFullyQualifiedPathRequest(  # type: ignore
                tenant_id=tenant_id,
                fully_qualified_path=fully_qualified_path,
                access_type=access_type,
            )

            metadata = SFDriveService._create_grpc_metadata(tenant_id)

            logger.info(f"Making gRPC call to SFDrive service with request {request}")

            # Define the gRPC call with retry
            @retry(
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=2, max=10),
                retry=retry_if_exception_type(grpc.RpcError),
                before_sleep=lambda retry_state: logger.warning(
                    f"Retrying SFDrive credentials request (attempt {retry_state.attempt_number}/3) after error: {retry_state.outcome.exception() if retry_state.outcome else 'Unknown error'}"
                ),
            )
            def _get_credentials() -> sf_drive_pb2.SfDriveCredentialsResponse:  # type: ignore
                return cls._stub.GetSfDriveCredentialsForFullyQualifiedPath(
                    request, metadata=metadata
                )

            # Execute gRPC call with retry
            response = _get_credentials()

            logger.info(
                "Received credentials response from SFDrive service successfully"
            )

            # Convert response to credentials model
            credentials = cls._convert_response_to_credentials(response)

            return credentials
        except RetryError as e:
            last_error = e.last_attempt.exception()
            if last_error is None:
                error_msg = (
                    "Failed to get S3 credentials after all retries: Unknown error"
                )
                logger.error(error_msg)
                raise Exception(error_msg)
            else:
                logger.error(
                    f"Failed to get S3 credentials after all retries: {last_error}"
                )
                raise last_error

        except Exception as e:
            error_msg = f"Error getting S3 credentials from SFDrive for path {fully_qualified_path}: {e}"
            logger.error(error_msg)
            raise Exception(error_msg)
