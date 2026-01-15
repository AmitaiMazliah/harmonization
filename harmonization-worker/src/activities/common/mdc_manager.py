import logging
from typing import Optional
from contextvars import ContextVar, Token

from temporalio import activity
from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)

class MDC(BaseSettings):
    """Mapped Diagnostic Context containing job-related identifiers."""

    data_stream_id: str = ""
    data_stream_job_id: str = ""
    connector_name: str = ""
    trace_id: str = ""
    activity_id: str = ""
    workflow_id: str = ""
    run_id: str = ""
    parent_workflow_id: str = ""
    parent_run_id: str = ""
    hudlo_files_path: str = ""
    udlo_table_name: str = ""
    tenant_id: str = ""
    tenant_core_id: str = ""
    caller_service_name: str = ""
    activity_attempt_number: str = ""
    partition_id: str = ""
    execution_id: str = ""
    activity_type: str = ""
    execution_result_path: str = ""
    hudlo_entries_path: str = ""

    @staticmethod
    def init() -> "MDC":
        """Initialize MDC from BaseActivityInput or any subclass.

        Creates MDC with shared fields first, then sets type-specific fields.

        Args:
            activity_input: The activity input containing shared fields
            activity_type: The type of activity being executed
        """
        # Get activity context info if available (empty string for local debugging/testing)
        try:
            activity_id = activity.info().activity_id
            activity_attempt_number = str(activity.info().attempt)
        except RuntimeError:
            # Not in activity context (local debugging or testing)
            logger.info("Not in activity context (local debugging or testing)")
            activity_id = ""
            activity_attempt_number = ""

        # Create MDC with all shared fields from BaseActivityInput
        mdc = MDC(
            # data_stream_id=activity_input.data_stream_id,
            # data_stream_job_id=activity_input.data_stream_job_id,
            # connector_name=activity_input.connector_name,
            # trace_id=activity_input.trace_id,
            activity_id=activity_id,
            # workflow_id=activity_input.workflow_id,
            # run_id=activity_input.run_id,
            # parent_workflow_id=activity_input.parent_workflow_id,
            # parent_run_id=activity_input.parent_run_id,
            # udlo_table_name=activity_input.udlo_table_name,
            # tenant_id=activity_input.tenant_id,
            # tenant_core_id=activity_input.tenant_core_id,
            activity_attempt_number=activity_attempt_number,
            # partition_id=activity_input.partition_id,
            # execution_id=activity_input.execution_id,
            # activity_type=activity_type.value,
        )

        # Set ActivityInput-specific fields
        # if isinstance(activity_input, ActivityInput):
        #     mdc.hudlo_files_path = activity_input.output_files_s3_uri

        return mdc


class MDCManager:
    """Manager class for MDC (Mapped Diagnostic Context) operations."""

    # Global context variable for runtime context
    _context_var: ContextVar[Optional[MDC]] = ContextVar("mdc", default=None)

    @classmethod
    def set_context(cls, mdc: MDC) -> Token[Optional[MDC]]:
        """Set the current context."""
        logger.info(f"Setting MDC context: {mdc}")
        return cls._context_var.set(mdc)

    @classmethod
    def get_context(cls) -> Optional[MDC]:
        """Get the current context."""
        return cls._context_var.get()

    @classmethod
    def reset_context(cls, token: Token[Optional[MDC]]) -> None:
        """Reset the current context."""
        current = cls._context_var.get()
        if not current:
            logger.warning("No MDC context to reset")
            return

        logger.debug(f"Resetting MDC context")
        cls._context_var.reset(token)
