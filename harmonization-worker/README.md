# Harmonization Worker

Temporal worker for processing harmonization workflows.

## Setup

```bash
uv venv
uv sync --all-extras
```

## Running the worker

```bash
PYTHONPATH=src uv run python src/worker.py
```

Or with custom Temporal address:

```bash
TEMPORAL_ADDRESS=localhost:7233 TEMPORAL_NAMESPACE=ek-harmonization-service PYTHONPATH=src uv run python src/worker.py
```
