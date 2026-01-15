import logging
from pathlib import Path
from typing import Mapping

from temporalio.client import Client

from config import TemporalConfig
from temporalio.service import HttpConnectProxyConfig, TLSConfig
from temporalio.contrib.pydantic import pydantic_data_converter
from tenacity import retry, stop_after_delay, wait_exponential

logger = logging.getLogger(__name__)


class TemporalClient(object):
    client = None
    worker_type = None

    def __init__(self, settings: TemporalConfig):
        self.settings = settings

    @retry(
        stop=stop_after_delay(
            6000
        ),  # Stop after 60 seconds (1 minute) of total backoff
        wait=wait_exponential(multiplier=1, min=1, max=1000),
        reraise=True,
    )
    async def create_client(self) -> None:
        try:
            if self.client is None:
                server_url = f"{self.settings.host}:{self.settings.port}"
                use_tls = self.settings.use_tls

                rpc_metadata: Mapping[str, str] = dict()
                tls_config: bool | TLSConfig = False

                if use_tls:
                    # Create proxy config for the proxy endpoint
                    proxy = self.settings.proxy_endpoint
                    if proxy:
                        HttpConnectProxyConfig(proxy)

                    # setting tls config
                    tls_config = TLSConfig()
                    tls_config.client_cert = Path(
                        self.settings.client_cert_path
                    ).read_bytes()
                    tls_config.client_private_key = Path(
                        self.settings.client_key_path
                    ).read_bytes()
                    ca_cert_path = self.settings.server_root_ca_cert_path
                    tls_config.server_root_ca_cert = Path(ca_cert_path).read_bytes()
                    logger.debug(f"ca_cert_path: {ca_cert_path}")

                logger.info(
                    f"   Attempting to connect to {server_url} (namespace: {self.settings.namespace})"
                )
                self.client = await Client.connect(
                    server_url,
                    namespace=self.settings.namespace,
                    rpc_metadata=rpc_metadata,
                    # http_connect_proxy_config=http_connect_proxy_config,
                    tls=tls_config,
                    data_converter=pydantic_data_converter,
                )

        except Exception as error:
            logger.error(f"Error: Client connection not established {error}.")
            raise
