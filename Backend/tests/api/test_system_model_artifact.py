import pytest


@pytest.mark.asyncio
async def test_download_registered_model_artifact(client):
    response = await client.get("/api/v1/system/models/FS-SEG-1.0.0/artifact")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/octet-stream"
    assert len(response.content) > 0


@pytest.mark.asyncio
async def test_unknown_model_artifact_returns_not_found(client):
    response = await client.get("/api/v1/system/models/unknown/artifact")

    assert response.status_code == 404
