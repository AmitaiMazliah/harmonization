import logging

# from sfdc.common.clients.interface import Connection
# from sfdc.common.clients.funnel import FunnelClient

from config import HarmonizationConfig

logger = logging.getLogger(__name__)


# def make_funnel_conn(settings: HarmonizationConfig) -> Connection:
#     """Returns a new connection to Funnel."""
#     endpoint = settings.funnel_endpoint
#     logger.info(f"Using Funnel endpoint from config: {endpoint}")
#     return Connection(
#         "funnel_default",
#         endpoint=endpoint,
#         requires_cert=endpoint.startswith("https://"),
#         requires_password=False,
#     )


# def get_funnel_client(settings: HarmonizationConfig) -> FunnelClient:
#     """Returns a new Funnel client."""
#     return FunnelClient(conn=make_funnel_conn(settings))
