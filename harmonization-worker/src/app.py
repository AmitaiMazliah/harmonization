import asyncio
import logging
from contextlib import asynccontextmanager
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from multiprocessing.managers import SyncManager
from typing import AsyncGenerator
from temporalio.client import Client
import uvicorn
from fastapi import FastAPI
from temporalio.worker import PollerBehaviorSimpleMaximum, SharedStateManager, Worker
from api.controller import router
from temporal_client import TemporalClient
from config import app_config
from observability_init import (
    init_observability,
    init_observability_worker,
)
from activities import normalize_pdf, upload_files_to_s3, upload_files_to_volume
from workflows import ConvertWorkflow

# Initialize observability at module load time
init_observability()

logger = logging.getLogger(__name__)


async def start_temporal_thread_workers(client: Client) -> None:
    """Start Temporal workers in the background, based on threads"""
    logger.info("🚀 Starting Temporal workers...")

    task_queue = app_config.temporal.main_task_queue

    # Main worker: runs workflows and thread-based activities on the default queue
    main_worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[ConvertWorkflow],
        activities=[
            upload_files_to_volume,
            upload_files_to_s3,
            normalize_pdf,
        ],
    )

    logger.info("✅ Main Worker configured with:")
    logger.info(f"   • Task Queue: {task_queue}")
    logger.info("   • Workflows: ConvertWorkflow")
    logger.info("   • Activities: upload_files_to_volume, upload_files_to_s3, normalize_pdf")
    logger.info("")
    logger.info("🔄 Main Worker started and waiting for tasks...")
    logger.info("")

    await main_worker.run()


async def start_temporal_process_pool_workers(client: Client) -> None:
    process_count = app_config.process_pool_max_workers
    logger.info(
        f"🚀 Starting Temporal process pool workers with {process_count} processes..."
    )

    # Create and start the SyncManager for inter-process state sharing
    sync_manager: SyncManager = SyncManager()
    sync_manager.start()

    try:
        with ProcessPoolExecutor(
            max_workers=process_count,
            mp_context=mp.get_context("spawn"),
            initializer=init_observability_worker,
        ) as activity_executor:
            task_queue = app_config.temporal.pdf_normalization_task_queue
            try:
                worker = Worker(
                    client,
                    task_queue=task_queue,
                    activity_executor=activity_executor,
                    activities=[],
                    # Ensure we only pull as many activity tasks from the queue as we can
                    # execute concurrently in the process pool.
                    max_concurrent_activities=process_count,
                    # Prefer poller behavior over deprecated max_concurrent_activity_task_polls
                    activity_task_poller_behavior=PollerBehaviorSimpleMaximum(
                        maximum=process_count
                    ),
                    # Required for sync activities with ProcessPoolExecutor
                    shared_state_manager=SharedStateManager.create_from_multiprocessing(
                        sync_manager
                    ),
                )
            except Exception as e:
                logger.error(f"Error starting worker: {e}")
                raise e

            logger.info("✅ Process Worker configured with:")
            logger.info(f"   • Task Queue: {task_queue}")
            logger.info(
                f"   • Activities: pdf_normalization (ProcessPoolExecutor, processes={process_count})"
            )
            logger.info("")
            logger.info("🔄 Process Worker started and waiting for tasks...")
            logger.info("")

            await worker.run()
    finally:
        sync_manager.shutdown()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Manage the lifecycle of the FastAPI app and Temporal worker"""
    # Startup: Load settings and create Temporal client

    # Create and connect Temporal client
    temporal_conn = TemporalClient(app_config.temporal)
    await temporal_conn.create_client()
    client = temporal_conn.client

    if client is None:
        logger.error("Failed to create Temporal client")
        raise Exception("Temporal client connection failed")

    # Store the client in app state for health checks
    app.state.temporal_client = client
    logger.info("✅ Temporal client connected and stored in app state")

    # Start the Temporal worker as a background task using the same client
    worker_task = asyncio.create_task(start_temporal_thread_workers(client))
    process_pool_worker_task = asyncio.create_task(
        start_temporal_process_pool_workers(client)
    )
    logger.info("✅ Temporal worker started as background task")

    try:
        yield
    finally:
        # Shutdown: cancel background tasks first (they are typically long-running)
        logger.info("🛑 Shutting down Temporal worker...")
        if worker_task is not None:
            worker_task.cancel()
        if process_pool_worker_task is not None:
            process_pool_worker_task.cancel()

        # Await cancellation completion without propagating CancelledError
        await asyncio.gather(
            *(t for t in [worker_task, process_pool_worker_task] if t is not None),
            return_exceptions=True,
        )
        logger.info("✅ Temporal worker shut down successfully")
        logger.info("✅ Temporal process pool worker shut down successfully")

    # Clean up temporal client
    app.state.temporal_client = None


# Create FastAPI app with enhanced documentation
app = FastAPI(
    lifespan=lifespan,
)

# Include API routes
app.include_router(router)


if __name__ == "__main__":
    init_observability()
    logger.info(f"🔄 App Config: {app_config}")

    # Start the web server
    # The Temporal worker will start automatically via the lifespan manager
    logger.info("🌐 Starting FastAPI server...")
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8080,
        log_level="info",
    )
