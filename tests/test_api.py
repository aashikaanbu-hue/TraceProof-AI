
from fastapi.testclient import TestClient
import api


client = TestClient(api.app)


def test_home_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "API is running"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_history_endpoint():
    response = client.get("/history")

    assert response.status_code == 200

    data = response.json()

    assert "total" in data
    assert "history" in data
    assert isinstance(data["history"], list)


def test_report_rejects_invalid_job_id():
    response = client.get("/report/invalid-id")

    assert response.status_code == 400


def test_download_rejects_invalid_job_id():
    response = client.get(
        "/download/invalid-id/repaired"
    )

    assert response.status_code == 400


def test_download_rejects_invalid_file_type():
    response = client.get(
        "/download/b53792e2-c45d-49ee-8122-ef47a2b88108/invalid"
    )

    assert response.status_code == 400
