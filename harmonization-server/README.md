# Harmonization Workflow Service

A FastAPI-based service for managing harmonization workflows.

## Setup

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

### Install dependencies

```bash
uv sync
```

### Install with dev dependencies

```bash
uv sync --all-extras
```

## Running the service

```bash
uv run uvicorn workflow.app:app --reload --host 0.0.0.0 --port 8000
```

## API Endpoints

### Start Workflow

**POST** `/api/harmonization/start-workflow`

Start a new harmonization workflow.

**Request Body:**

```json
{
  "tenant": {
    "id": "a360/falcondev/19e396fa52d94a1cb83cc7aff0780057",
    "coreId": "core/pa319qyjjqru0rspi9xm2x0t91hj/00Dxx0000006GnjEAE"
  },
  "dataStreamName": "cdp_Sarika_Zoomin_DLO_ds_1759983626031",
  "dataStreamIdString": "292b8664-a564-47e1-84d1-43d92f00fbc6",
  "dataStreamJobId": "8bacb62b-78fa-4003-9797-36cb514f5e16",
  "tableName": "Sarika_Zoomin_DLO__dll",
  "startTime": "2025-11-24T08:01:07Z",
  "endTime": "2025-11-24T08:22:09.795Z"
}
```

**Response:**

```json
{
  "status": "accepted",
  "workflowId": "uuid-string",
  "message": "Workflow started for tenant..."
}
```

### Health Check

**GET** `/health`

Returns service health status.

## Development

### Run tests

```bash
uv run pytest
```

### Run linter

```bash
uv run ruff check .
```

### Run type checker

```bash
uv run mypy src/
```
