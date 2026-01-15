"""Temporal client configuration."""

import os

from temporalio.client import Client

TEMPORAL_ADDRESS = os.getenv("TEMPORAL_ADDRESS", "localhost:7233")
TEMPORAL_NAMESPACE = os.getenv("TEMPORAL_NAMESPACE", "ek-harmonization-service")

# Global Temporal client - initialized on app startup
temporal_client: Client | None = None


async def init_temporal_client() -> None:
    """Initialize the Temporal client."""
    global temporal_client
    temporal_client = await Client.connect(TEMPORAL_ADDRESS, namespace=TEMPORAL_NAMESPACE)


async def close_temporal_client() -> None:
    """Close the Temporal client connection."""
    global temporal_client
    temporal_client = None


def get_temporal_client() -> Client:
    """Get the Temporal client.

    Returns:
        The initialized Temporal client.

    Raises:
        RuntimeError: If the client has not been initialized.
    """
    if temporal_client is None:
        raise RuntimeError("Temporal client not initialized")
    return temporal_client
