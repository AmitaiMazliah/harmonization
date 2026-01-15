import logging
import os

# from sfdc.scone.config import SconeConfig
# from sfdc.scone.info import EnvType, SconeInfo

from config import app_config
from logger import setup_logging
from telemetry import setup_telemetry

logger = logging.getLogger(__name__)

_INITIALIZED = False


# def build_scone_config() -> SconeConfig:
#     return SconeConfig(
#         service_name=app_config.scone.service_name,
#         dev_mode=app_config.scone.dev_mode,
#         metrics_start_publisher=app_config.metrics.start_publisher,
#         metrics_log_only_publisher=app_config.metrics.log_only_publisher,
#     )


# def build_scone_info() -> SconeInfo:
#     try:
#         environment_type = EnvType(app_config.falcon.environment_type)
#     except ValueError:
#         environment_type = EnvType.unknown

#     return SconeInfo(
#         substrate=app_config.falcon.substrate,
#         environment=app_config.falcon.environment,
#         environment_type=environment_type,
#         falcon_instance=app_config.falcon.instance,
#         functional_domain=app_config.falcon.functional_domain,
#         cell=app_config.falcon.cell_instance,
#         service_instance=app_config.falcon.service_instance,
#         k8s_cluster=app_config.falcon.cluster_name,
#         k8s_namespace=app_config.falcon.namespace,
#         hostname=os.environ.get("HOSTNAME", "localhost"),
#     )


def init_observability() -> None:
    """
    Idempotent, per-process observability initialization.

    This is safe to call from:
    - the main process (__main__)
    - ProcessPoolExecutor child process initializers (spawn)
    """
    global _INITIALIZED
    if _INITIALIZED:
        logger.info("Observability already initialized in this process; skipping")
        return

    setup_logging()

    # scone_config = build_scone_config()
    # scone_info = build_scone_info()

    # setup_telemetry(app_config, scone_config, scone_info)

    _INITIALIZED = True
    logger.info(f"Observability initialized")


def init_observability_worker() -> None:
    """ProcessPoolExecutor initializer for child processes."""
    logger.info("Initializing process worker with pid %s", os.getpid())
    init_observability()
