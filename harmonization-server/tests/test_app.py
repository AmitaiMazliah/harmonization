"""Tests for the workflow app."""

import io
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def test_health_check() -> None:
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_start_workflow() -> None:
    """Test start workflow endpoint."""
    request_data = {
        "tenant": {
            "id": "a360/falcondev/19e396fa52d94a1cb83cc7aff0780057",
            "coreId": "core/pa319qyjjqru0rspi9xm2x0t91hj/00Dxx0000006GnjEAE",
        },
        "dataStreamName": "cdp_Sarika_Zoomin_DLO_ds_1759983626031",
        "dataStreamIdString": "292b8664-a564-47e1-84d1-43d92f00fbc6",
        "dataStreamJobId": "8bacb62b-78fa-4003-9797-36cb514f5e16",
        "tableName": "Sarika_Zoomin_DLO__dll",
        "startTime": "2025-11-24T08:01:07Z",
        "endTime": "2025-11-24T08:22:09.795Z",
    }

    response = client.post("/api/harmonization/start-workflow", json=request_data)
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "accepted"
    assert "workflowId" in data
    assert "Workflow started" in data["message"]


@patch("routers.convert.Client.connect")
def test_convert_file(mock_connect: AsyncMock) -> None:
    """Test convert file endpoint."""
    mock_client = AsyncMock()
    mock_connect.return_value = mock_client

    file_content = b"test file content"
    files = {"file": ("test.txt", io.BytesIO(file_content), "text/plain")}

    response = client.post("/api/convert", files=files)
    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "accepted"
    assert "conversionId" in data
    assert data["filename"] == "test.txt"
    assert data["contentType"] == "text/plain"
    assert "accepted for conversion" in data["message"]
    mock_client.start_workflow.assert_called_once()