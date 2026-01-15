import os
import logging
from typing import List, Optional, Iterable

from opentelemetry.metrics import CallbackOptions, Observation, set_meter_provider
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.instrumentation.system_metrics import SystemMetricsInstrumentor
from opentelemetry.instrumentation.system_metrics import _DEFAULT_CONFIG
from opentelemetry.sdk.metrics.export import (
    MetricReader,
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk.metrics.view import View
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor
from opentelemetry.semconv.trace import SpanAttributes

# from sfdc.scone.config import SconeConfig
# from sfdc.scone.info import SconeInfo
# from sfdc.scone.telemetry.funnel import FunnelMetricExporter

from config import HarmonizationConfig
# from funnel import get_funnel_client

logger = logging.getLogger(__name__)


def create_system_metrics_views_with_service_prefix(service_name: str) -> List[View]:
    """Create Views to add service name prefix to all system and process metrics."""
    from platform import python_implementation

    views = []

    # Add Views for all _DEFAULT_CONFIG metrics (covers most metrics correctly)
    for metric_name in _DEFAULT_CONFIG.keys():
        views.append(
            View(
                instrument_name=metric_name,
                name=f"{service_name}.{metric_name}",
            )
        )

    # Add explicit Views for metrics we know get renamed differently
    python_impl = python_implementation().lower()

    # Runtime metrics that get python implementation inserted
    runtime_actual_metrics = [
        f"process.runtime.{python_impl}.memory",
        f"process.runtime.{python_impl}.cpu_time",  # Note: cpu_time not cpu.time
        f"process.runtime.{python_impl}.gc_count",
        f"process.runtime.{python_impl}.thread_count",
        f"process.runtime.{python_impl}.cpu.utilization",
        f"process.runtime.{python_impl}.context_switches",
    ]

    for metric_name in runtime_actual_metrics:
        views.append(
            View(
                instrument_name=metric_name,
                name=f"{service_name}.{metric_name}",
            )
        )

    # Network metric that uses underscore instead of dot
    views.append(
        View(
            instrument_name="system.network.dropped_packets",  # actual name
            name=f"{service_name}.system.network.dropped_packets",
        )
    )

    return views


def setup_metrics(
    app_config: HarmonizationConfig,
    resource: Resource,
    # config: SconeConfig,
    # info: SconeInfo,
    extra_metric_readers: Optional[List[MetricReader]] = None,
) -> None:
    metric_readers: List[MetricReader] = []
    if extra_metric_readers:
        metric_readers.extend(extra_metric_readers)

    # if config.metrics_start_publisher:
    #     logger.info(
    #         "Starting metrics publisher collection_interval=%s log_only_publisher=%s",
    #         config.metrics_collection_interval,
    #         config.metrics_log_only_publisher,
    #     )
    #     if config.metrics_log_only_publisher:
    #         metric_exporter = ConsoleMetricExporter()
    #     else:
    #         metric_exporter = FunnelMetricExporter(
    #             config, info, funnel=get_funnel_client(app_config)
    #         )
    #     metric_readers.append(
    #         PeriodicExportingMetricReader(
    #             metric_exporter,
    #             export_interval_millis=config.metrics_collection_interval * 1000,
    #         )
    #     )
    # else:
    #     logger.info("Metrics publisher is disabled")

    # Create Views to automatically add service name prefix to all system/process metrics
    # system_metric_views = create_system_metrics_views_with_service_prefix(
    #     config.service_name
    # )

    views = [
        View(
            instrument_name="http.*",
            attribute_keys={
                # Only keep low-cardinality attributes.
                SpanAttributes.HTTP_METHOD,
                SpanAttributes.HTTP_SCHEME,
                SpanAttributes.HTTP_FLAVOR,
                SpanAttributes.HTTP_TARGET,
                SpanAttributes.HTTP_STATUS_CODE,
            },
        ),
        # *system_metric_views,  # Add system metrics views with service name prefix
    ]

    meter_provider = MeterProvider(
        resource=resource, metric_readers=metric_readers, views=views
    )
    set_meter_provider(meter_provider)
    SystemMetricsInstrumentor().instrument()
    meter = meter_provider.get_meter("sfdc.scone")

    # Register standard metrics.
    # def get_uptime(options: CallbackOptions) -> Iterable[Observation]:
    #     yield Observation(int(info.uptime.total_seconds() * 1000))

    meter.create_observable_gauge(
        "standard.uptime",
        # callbacks=[get_uptime],
        description="Number of milliseconds since the service has started",
    )

    def get_scone_flavor(options: CallbackOptions) -> Iterable[Observation]:
        # Tracks different flavours of Scone. Python is assigned 3.
        yield Observation(3)

    meter.create_observable_gauge(
        "standard.scone.flavor",
        callbacks=[get_scone_flavor],
        description="Identifier of Scone flavor",
    )

    # def get_scone_version(options: CallbackOptions) -> Iterable[Observation]:
    #     yield Observation(info.version_int)

    meter.create_observable_gauge(
        "standard.scone.version",
        # callbacks=[get_scone_version],
        description="Version of Scone the service is using",
    )


def setup_telemetry(
    app_config: HarmonizationConfig,
    # config: SconeConfig,
    # info: SconeInfo,
    extra_metric_readers: Optional[List[MetricReader]] = None,
    extra_span_processors: Optional[List[SpanProcessor]] = None,
) -> None:
    """Configure the telemetry system.

    Args:
        config: Scone app configuration.
        info: Scone runtime information.
        extra_metric_readers: Additional metric readers (useful for tests).
        extra_span_processors: Additional span processors (useful for tests).
    """
    # Install the default instrumentors. Those are the ones required by Shortbread
    # or Commons. User is free to configure any other instrumentor it needs.
    RequestsInstrumentor().instrument()
    LoggingInstrumentor().instrument()

    # Create resource with default resource detectors.
    os.environ["OTEL_EXPERIMENTAL_RESOURCE_DETECTORS"] = "process"
    resource = Resource.create({"service.name": app_config.scone.service_name})

    setup_metrics(app_config, resource, extra_metric_readers)
