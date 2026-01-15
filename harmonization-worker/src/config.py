import re
from enum import Enum
from typing import Annotated, Optional
from pydantic import BaseModel, Field, model_validator
from pydantic_settings import (
    BaseSettings,
    EnvSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
    DotEnvSettingsSource,
)


def _strip_region_suffix(instance: str) -> str:
    """
    Remove region suffix from instance name (e.g., 'dev1-uswest2' -> 'dev1', 'aws-dev1-uswest2' -> 'aws-dev1').

    Region suffixes typically follow patterns like: uswest2, useast1, euwest1, etc.
    Pattern: dash followed by letters and ending with digits (e.g., -uswest2, -useast1).
    """
    # Pattern to match region suffixes: dash, letters, then digits at the end
    # This matches common AWS region patterns like -uswest2, -useast1, -euwest1, etc.
    region_pattern = r"-[a-z]+\d+$"  # $ anchors match to the end of string
    return re.sub(region_pattern, "", instance, flags=re.IGNORECASE)


class Environment(str, Enum):
    """Environment enumeration for application environments."""

    LOCAL = "local"
    AWS = "aws"


class FalconConfig(BaseModel):
    instance: Annotated[str, Field(default=Environment.LOCAL.value)]
    substrate: Annotated[str, Field(default=Environment.AWS.value)]
    environment: Annotated[str, Field(default="dev")]
    environment_type: Annotated[str, Field(default="dev")]
    functional_domain: Annotated[str, Field(default="user-domain")]
    cell_instance: Annotated[Optional[str], Field(default=None)]
    service_instance: Annotated[Optional[str], Field(default=None)]
    ingress_gateway_host: Annotated[
        str,
        Field(
            default="a360.cdp.cdp001.test1-uswest2.aws.sfdc.cl",
            description="Ingress gateway host for Falcon",
        ),
    ]
    cluster_name: Annotated[str, Field(default="")]
    namespace: Annotated[str, Field(default="cdp")]


class SconeConfig(BaseModel):
    service_name: Annotated[
        str,
        Field(
            default="ek-harmonization-python-workers-service",
            description="Service name for Scone configuration",
        ),
    ]
    dev_mode: Annotated[
        bool,
        Field(default=False, description="Enable development mode"),
    ]


class TemporalConfig(BaseModel):
    # Certificate paths
    server_root_ca_cert_path: Annotated[
        str,
        Field(
            default="/etc/identity/ca/cacerts.pem",
            description="Temporal server root CA certificate path",
        ),
    ]
    client_cert_path: Annotated[
        str,
        Field(
            default="/etc/identity/client/certificates/client.pem",
            description="Temporal client certificate path",
        ),
    ]
    client_key_path: Annotated[
        str,
        Field(
            default="/etc/identity/client/keys/client-key.pem",
            description="Temporal client key path",
        ),
    ]

    host: Annotated[
        str,
        Field(
            default="temporalfrontend1-proxy.sfproxy.{functional_domain}.{instance}.aws.sfdc.cl",
            description="Temporal host",
        ),
    ]
    port: Annotated[
        int,
        Field(
            default=10443,
            description="Temporal port",
        ),
    ]
    namespace: Annotated[
        str,
        Field(
            default="ek-harmonization-service",
            description="Temporal namespace",
        ),
    ]
    use_tls: Annotated[
        bool,
        Field(
            default=True,
            description="Use TLS",
        ),
    ]
    proxy_endpoint: Annotated[
        Optional[str],
        Field(
            default="publicproxy.local.sfdc.net:8443",
            description="Proxy endpoint",
        ),
    ]
    main_task_queue: Annotated[
        str,
        Field(
            default="python-thread-workers-queue",
            description="Main task queue",
        ),
    ]
    pdf_normalization_task_queue: Annotated[
        str,
        Field(
            default="python-process-workers-queue",
            description="PDF normalization task queue",
        ),
    ]


class MetricsConfig(BaseModel):
    start_publisher: Annotated[
        bool,
        Field(
            default=True,
            description="Whether to start metrics publisher",
        ),
    ]
    log_only_publisher: Annotated[
        bool,
        Field(
            default=False,
            description="Whether to use log-only publisher",
        ),
    ]


class AwsCredentialsConfig(BaseModel):
    region: Annotated[
        Optional[str],
        Field(
            default="us-west-2",
            description="AWS Region",
        ),
    ]

    access_key_id: Annotated[
        Optional[str],
        Field(
            default=None,
            description="AWS access key ID",
        ),
    ]
    secret_access_key: Annotated[
        Optional[str],
        Field(
            default=None,
            description="AWS secret access key",
        ),
    ]
    session_token: Annotated[
        Optional[str],
        Field(
            default=None,
            description="AWS session token",
        ),
    ]


class SFDriveConfig(BaseModel):
    hostname: Annotated[
        str,
        Field(
            default="internal.istio-system.{functional_domain}.{instance}.aws.sfdc.cl",
            description="The gRPC server host for SFDrive service",
        ),
    ]
    port: Annotated[
        int,
        Field(
            default=80,
            description="The gRPC server port for SFDrive service",
        ),
    ]
    credentials_ttl: Annotated[
        int,
        Field(
            default=3600,
            description="Time-to-live (in seconds) for cached credentials",
        ),
    ]


class S3Config(BaseModel):
    endpoint: Annotated[
        Optional[str],
        Field(
            default=None,
            description="Custom S3 endpoint",
        ),
    ]

    max_retries: Annotated[
        int,
        Field(
            default=3,
            description="Maximum number of retry attempts for S3 operations",
        ),
    ]
    operation_timeout: Annotated[
        int,
        Field(
            default=600,
            description="Timeout duration in seconds for S3 operations",
        ),
    ]
    use_sfdrive_credentials: Annotated[
        bool,
        Field(
            default=True,
            description="Whether to use SFDrive for S3 authentication. If disabled, the system will use default AWS credentials.",
        ),
    ]


class HarmonizationConfig(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
    )

    # use validation alias as the value already passed by EK
    harmonization_internal_bucket: Annotated[
        str,
        Field(
            default="cdp001-dev1-ek-harmonization-internal-bucket",
            description="The internal bucket for the harmonization job",
        ),
    ]

    # External service endpoints (custom env var since it doesn't fit EK_ prefix)
    funnel_endpoint: Annotated[
        str,
        Field(
            default="http://ajna-api.salesforce.com:80",
            description="The endpoint for the Funnel service",
            alias="EXTERNAL_FUNNEL_ENDPOINT",  # Custom env var since it doesn't fit EK_ prefix
        ),
    ]

    process_pool_max_workers: Annotated[
        int,
        Field(
            default=5,
            description="Maximum number of worker processes for the process pool",
        ),
    ]

    temporal: Annotated[
        TemporalConfig,
        Field(default_factory=TemporalConfig),
    ]
    falcon: Annotated[
        FalconConfig,
        Field(default_factory=FalconConfig),
    ]
    scone: Annotated[
        SconeConfig,
        Field(default_factory=SconeConfig),
    ]
    metrics: Annotated[
        MetricsConfig,
        Field(default_factory=MetricsConfig),
    ]
    aws: Annotated[
        AwsCredentialsConfig,
        Field(default_factory=AwsCredentialsConfig),
    ]
    sfdrive: Annotated[
        SFDriveConfig,
        Field(default_factory=SFDriveConfig),
    ]
    s3: Annotated[
        S3Config,
        Field(default_factory=S3Config),
    ]

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """
        Customise the settings sources to include the yaml file.
        priority:
        1. Environment variables
        2. .env file
        3. remote yaml file
        4. local yaml file
        5. file secret settings
        """
        return (
            init_settings,
            EnvSettingsSource(
                settings_cls, case_sensitive=False, env_nested_delimiter="__"
            ),
            DotEnvSettingsSource(
                settings_cls,
                env_file=".env",
                case_sensitive=False,
                env_nested_delimiter="__",
            ),
            YamlConfigSettingsSource(
                settings_cls, yaml_file="/config/settings.yaml"
            ),  # Configmap settings.yaml
            YamlConfigSettingsSource(
                settings_cls, yaml_file="settings.yaml"
            ),  # Local settings.yaml
            file_secret_settings,
        )

    @model_validator(mode="after")
    def _set_bucket_from_falcon_config(self) -> "HarmonizationConfig":
        """
        Auto-set harmonization_internal_bucket from falcon_config if not explicitly set
        via COM_SALESFORCE_CDP_EK_INTERNAL_BUCKET_NAME env var (validation_alias).
        """
        # Only auto-set if the field was not explicitly provided via validation_alias
        if "harmonization_internal_bucket" not in self.model_fields_set:
            domain = self.falcon.functional_domain
            instance = _strip_region_suffix(self.falcon.instance)
            self.harmonization_internal_bucket = (
                f"{domain}-{instance}-ek-harmonization-internal-bucket"
            )
        return self


def load_app_config() -> HarmonizationConfig:
    app_config = HarmonizationConfig()
    app_config.temporal.host = (
        app_config.temporal.host.format(
            functional_domain=app_config.falcon.functional_domain,
            instance=app_config.falcon.instance,
        )
        if app_config.temporal.host
        else app_config.temporal.host
    )
    app_config.sfdrive.hostname = (
        app_config.sfdrive.hostname.format(
            functional_domain=app_config.falcon.functional_domain,
            instance=app_config.falcon.instance,
        )
        if app_config.sfdrive.hostname
        else app_config.sfdrive.hostname
    )
    return app_config


app_config = load_app_config()
