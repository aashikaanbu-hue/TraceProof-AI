
from fastapi.testclient import TestClient
from uuid import UUID, uuid4
import api


# Authenticated test client
client = TestClient(
    api.app,
    headers={"X-API-Key": api.API_KEY}
)

# Unauthenticated test client
unauthenticated_client = TestClient(api.app)


def make_upload_files(
    source_filename="source.csv",
    source_content=b"order_id,order_date,amount\n1,2025-01-01,100\n",
    target_filename="target.csv",
    target_content=b"order_id,order_date,amount\n1,2025-01-01,100\n"
):
    return {
        "source": (source_filename, source_content, "text/csv"),
        "target": (target_filename, target_content, "text/csv")
    }


def make_upload_data():
    return {
        "key_column": "order_id",
        "date_column": "order_date",
        "amount_column": "amount"
    }


def test_home_endpoint():
    response = unauthenticated_client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "API is running"


def test_health_endpoint():
    response = unauthenticated_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_request_size_limit_rejects_large_request():
    response = client.post(
        "/upload",
        content=b"x" * (api.MAX_REQUEST_SIZE + 1),
        headers={"Content-Type": "application/octet-stream"}
    )

    assert response.status_code == 413
    assert "21 MB" in response.json()["detail"]



def test_authentication_rejects_missing_api_key():
    response = unauthenticated_client.get("/history")
    assert response.status_code == 401


def test_authentication_rejects_invalid_api_key():
    response = TestClient(
        api.app,
        headers={"X-API-Key": "invalid-test-key"}
    ).get("/history")

    assert response.status_code == 401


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


def test_report_rejects_nonexistent_job_id():
    response = client.get(f"/report/{uuid4()}")
    assert response.status_code == 404


def test_download_rejects_invalid_job_id():
    response = client.get("/download/invalid-id/repaired")
    assert response.status_code == 400


def test_download_rejects_invalid_file_type():
    response = client.get(
        "/download/b53792e2-c45d-49ee-8122-ef47a2b88108/invalid"
    )
    assert response.status_code == 400


def test_upload_rejects_non_csv_file():
    response = client.post(
        "/upload",
        files=make_upload_files(source_filename="source.txt"),
        data=make_upload_data()
    )
    assert response.status_code == 400
    assert "CSV" in response.json()["detail"]


def test_upload_rejects_empty_csv():
    response = client.post(
        "/upload",
        files=make_upload_files(source_content=b""),
        data=make_upload_data()
    )
    assert response.status_code == 400


def test_upload_rejects_invalid_csv_encoding():
    response = client.post(
        "/upload",
        files=make_upload_files(source_content=b"\xff\xfe\xfa"),
        data=make_upload_data()
    )
    assert response.status_code == 400


def test_upload_rejects_missing_required_column():
    response = client.post(
        "/upload",
        files=make_upload_files(
            source_content=(
                b"wrong_column,order_date,amount\n"
                b"1,2025-01-01,100\n"
            )
        ),
        data=make_upload_data()
    )
    assert response.status_code == 400


def test_upload_rejects_file_larger_than_10_mb():
    response = client.post(
        "/upload",
        files=make_upload_files(
            source_content=b"x" * (api.MAX_FILE_SIZE + 1)
        ),
        data=make_upload_data()
    )
    assert response.status_code == 413
    assert "10 MB" in response.json()["detail"]


def test_upload_rejects_missing_form_fields():
    response = client.post(
        "/upload",
        files=make_upload_files(),
        data={
            "key_column": "order_id",
            "date_column": "order_date"
        }
    )
    assert response.status_code == 422


def test_upload_rejects_blank_column_names():
    response = client.post(
        "/upload",
        files=make_upload_files(),
        data={
            "key_column": "   ",
            "date_column": "order_date",
            "amount_column": "amount"
        }
    )
    assert response.status_code == 400
    assert "Column names cannot be blank" in response.json()["detail"]


def test_upload_valid_csv_successfully():
    response = client.post(
        "/upload",
        files=make_upload_files(),
        data=make_upload_data()
    )
    assert response.status_code == 200

    data = response.json()
    assert data["message"] == "TraceProof analysis completed"

    job_id = data["job_id"]
    UUID(job_id)

    report_path = api.BASE_OUTPUT_DIR / job_id / "report.json"
    assert report_path.is_file()

    report_response = client.get(f"/report/{job_id}")
    assert report_response.status_code == 200
    assert isinstance(report_response.json(), dict)


def test_download_repaired_csv_successfully():
    upload_response = client.post(
        "/upload",
        files=make_upload_files(),
        data=make_upload_data()
    )
    assert upload_response.status_code == 200

    job_id = upload_response.json()["job_id"]
    response = client.get(f"/download/{job_id}/repaired")

    assert response.status_code == 200
    assert "attachment" in response.headers.get("content-disposition", "")
    assert len(response.content) > 0


def test_download_rejects_nonexistent_job_id():
    response = client.get(f"/download/{uuid4()}/repaired")
    assert response.status_code == 404


def test_all_report_downloads_successfully():
    upload_response = client.post(
        "/upload",
        files=make_upload_files(),
        data=make_upload_data()
    )
    assert upload_response.status_code == 200

    job_id = upload_response.json()["job_id"]

    for file_type in [
        "repaired",
        "report_json",
        "report_html",
        "unexplained"
    ]:
        response = client.get(f"/download/{job_id}/{file_type}")
        assert response.status_code == 200, file_type
        assert len(response.content) > 0, file_type
