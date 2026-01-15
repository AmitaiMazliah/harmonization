from typing import Annotated
from pydantic import BaseModel, Field


class HeartbeatConfig(BaseModel):
    enabled: Annotated[
        bool,
        Field(
            default=False,
            description="Whether to enable heartbeats",
        ),
    ]
    interval_seconds: Annotated[
        int,
        Field(
            default=10,
            description="Interval in seconds to send heartbeats to Temporal",
        ),
    ]


class ActivityConfig(BaseModel):
    heartbeat: Annotated[
        HeartbeatConfig,
        Field(default_factory=HeartbeatConfig),
    ]
