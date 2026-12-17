
from fastapi.testclient import TestClient
from uuid import UUID
from pathlib import Path
import api


client = TestClient(api.app)


def make_upload_files(
    source_filename="source.csv",
    source_content=b"order_id,order_date,amount\n1,2025-01-01,100\n",
    target_filename="target.csv",
    target_content=b"order_id,order_date,amount\n1,2025-01-01,100\n"
):
    return {
        "source": (
            source_filename,
            source_content,
            "text/csv"
        ),
        "target": (
            target_filename,
            target_content,
            "text/csv"
        )
    }


def make_upload_data():
    return {
        "key_column": "order_id",
        "date_column": "order_date",
        "amount_column": "amount"
    }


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


def test_upload_rejects_non_csv_file():
    files = make_upload_files(
        source_filename="source.txt"
    )

    response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert response.status_code == 400
    assert "CSV" in response.json()["detail"]


def test_upload_rejects_empty_csv():
    files = make_upload_files(
        source_content=b""
    )

    response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert response.status_code == 400


def test_upload_rejects_invalid_csv_encoding():
    files = make_upload_files(
        source_content=b"\xff\xfe\xfa"
    )

    response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert response.status_code == 400


def test_upload_rejects_missing_required_column():
    files = make_upload_files(
        source_content=(
            b"wrong_column,order_date,amount\n"
            b"1,2025-01-01,100\n"
        )
    )

    response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert response.status_code == 400


def test_upload_valid_csv_successfully():
    files = make_upload_files()

    response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "TraceProof analysis completed"

    job_id = data["job_id"]

    # Check that Job ID is a valid UUID.
    UUID(job_id)

    # Check that analysis report was created.
    report_path = (
        api.BASE_OUTPUT_DIR
        / job_id
        / "report.json"
    )

    assert report_path.is_file()

    # Check that report can be retrieved.
    report_response = client.get(
        f"/report/{job_id}"
    )

    assert report_response.status_code == 200
    assert isinstance(report_response.json(), dict)


def test_download_repaired_csv_successfully():
    files = make_upload_files()

    upload_response = client.post(
        "/upload",
        files=files,
        data=make_upload_data()
    )

    assert upload_response.status_code == 200

    job_id = upload_response.json()["job_id"]

    download_response = client.get(
        f"/download/{job_id}/repaired"
    )

    assert download_response.status_code == 200
    assert "attachment" in download_response.headers.get(
        "content-disposition", ""
    )
    assert len(download_response.content) > 0


def test_all_report_downloads_successfully():
    upload_response = client.post(
        "/upload",
        files=make_upload_files(),
        data=make_upload_data()
    )

    assert upload_response.status_code == 200

    job_id = upload_response.json()["job_id"]

    file_types = [
        "repaired",
        "report_json",
        "report_html",
        "unexplained"
    ]

    for file_type in file_types:
        response = client.get(
            f"/download/{job_id}/{file_type}"
        )

        assert response.status_code == 200, (
            f"Download failed for {file_type}"
        )

        assert len(response.content) > 0, (
            f"Empty file for {file_type}"
        )
