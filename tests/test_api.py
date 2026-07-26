from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    json_data = response.json()
    assert "message" in json_data


def test_health_endpoint():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["status"] == "healthy"


def test_result_cache_service():
    from app.services.cache_service import result_cache
    from app.schemas.zoning import ZoningAgentResponse, MapVersionInfo

    mock_resp = ZoningAgentResponse(
        target_location="Princeton, TX",
        total_maps_found=1,
        downloaded_pdf_count=1,
        non_pdf_count=0,
        maps=[MapVersionInfo(title="Test Map", url="https://example.com/test.pdf", file_type="pdf", is_downloadable=True)],
        latest_map=MapVersionInfo(title="Test Map", url="https://example.com/test.pdf", file_type="pdf", is_downloadable=True),
        latest_map_reasoning="Test reasoning",
        llm_calls_made=1,
        execution_time_seconds=1.0
    )
    result_cache.set_result(mock_resp)
    cached = result_cache.get_result()
    assert cached is not None
    assert cached.latest_map.title == "Test Map"

    # Test /latest endpoint served from cache
    response = client.get("/api/v1/zoning-map/latest")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["from_cache"] is True
    assert json_data["llm_calls_made"] == 0

