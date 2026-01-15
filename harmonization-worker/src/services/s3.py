"""S3 client management for the harmonization worker."""

import logging
import os
import re

import aioboto3

logger = logging.getLogger(__name__)

# S3 configuration
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL")  # For LocalStack: http://localhost:4566
S3_BUCKET = os.getenv("S3_BUCKET", "harmonization")

# Global session
_s3_session: aioboto3.Session | None = None


def get_s3_session() -> aioboto3.Session:
    """Get or create the S3 session."""
    global _s3_session
    if _s3_session is None:
        if S3_ENDPOINT_URL:
            # LocalStack - clear any AWS env vars and use dummy credentials
            for key in ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_SECURITY_TOKEN"]:
                os.environ.pop(key, None)
            _s3_session = aioboto3.Session(
                aws_access_key_id="test",
                aws_secret_access_key="test",
                region_name="us-east-1",
            )
            logger.info(f"S3 session created for LocalStack at {S3_ENDPOINT_URL}")
        else:
            _s3_session = aioboto3.Session()
            logger.info("S3 session created for AWS")
    return _s3_session


def get_s3_client_kwargs() -> dict:
    """Get kwargs for creating an S3 client."""
    kwargs = {}
    if S3_ENDPOINT_URL:
        kwargs["endpoint_url"] = S3_ENDPOINT_URL
    return kwargs


def is_s3_path(path: str) -> bool:
    """Check if a path is an S3 path."""
    return path.startswith("s3://")


def parse_s3_path(s3_path: str) -> tuple[str, str]:
    """Parse an S3 path into bucket and key.

    Args:
        s3_path: S3 path in format s3://bucket/key

    Returns:
        Tuple of (bucket, key)

    Raises:
        ValueError: If the path is not a valid S3 path
    """
    match = re.match(r"s3://([^/]+)/(.+)", s3_path)
    if not match:
        raise ValueError(f"Invalid S3 path: {s3_path}")
    return match.group(1), match.group(2)
