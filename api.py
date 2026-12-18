
import os
import json
import secrets
from pathlib import Path
from uuid import uuid4, UUID
from datetime import datetime
from io import BytesIO

import pandas as pd
import traceproof

from dotenv import load_dotenv

from fastapi import (
    FastAPI,
    UploadFile,
    File,
    HTTPException,
    Form,
    Depends,
    Security,
    Request
)

from fastapi.security import APIKeyHeader
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address


load_dotenv()

API_KEY = os.getenv("TRACEPROOF_API_KEY")

if not API_KEY:
    raise RuntimeError(
        "TRACEPROOF_API_KEY is missing. "
        "Add it to the root .env file."
    )


# Request size configuration
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_REQUEST_SIZE = 21 * 1024 * 1024


# Custom exception
class RequestTooLarge(Exception):
    pass


# Total request-size middleware
class RequestSizeLimitMiddleware:

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):

        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length = None

        for name, value in scope.get("headers", []):
            if name.lower() == b"content-length":
                try:
                    content_length = int(value)
                except ValueError:
                    content_length = None
                break

        async def send_error_response():

            body = json.dumps({
                "detail": "Total request size exceeds the 21 MB limit"
            }).encode("utf-8")

            await send({
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode())
                ]
            })

            await send({
                "type": "http.response.body",
                "body": body
            })

        if content_length is not None and content_length > self.max_bytes:
            await send_error_response()
            return

        received_bytes = 0

        async def limited_receive():

            nonlocal received_bytes

            message = await receive()

            if message["type"] == "http.request":

                received_bytes += len(message.get("body", b""))

                if received_bytes > self.max_bytes:
                    raise RequestTooLarge()

            return message

        try:
            await self.app(scope, limited_receive, send)

        except RequestTooLarge:
            await send_error_response()


# Rate limiter
limiter = Limiter(
    key_func=get_remote_address
)


api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


app = FastAPI(
    title="TraceProof AI API",
    description="Data Integrity Verification and Minimal Repair Engine",
    version="1.3.0"
)


app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)


# Middleware configuration
app.add_middleware(
    RequestSizeLimitMiddleware,
    max_bytes=MAX_REQUEST_SIZE
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


BASE_OUTPUT_DIR = (
    Path(__file__).resolve().parent
    / "traceproof_out"
    / "api_runs"
)


ALLOWED_DOWNLOADS = {
    "repaired": "repaired_target.csv",
    "report_json": "report.json",
    "report_html": "report.html",
    "unexplained": "unexplained_issues.csv"
}


def verify_api_key(api_key: str = Security(api_key_header)):

    if not api_key or not secrets.compare_digest(api_key, API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "ApiKey"}
        )


async def read_csv_upload(file: UploadFile, label: str):

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail=f"{label} file must be a CSV"
        )

    content = bytearray()

    while True:
        chunk = await file.read(1024 * 1024)

        if not chunk:
            break

        content.extend(chunk)

        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"{label} file exceeds the 10 MB size limit"
            )

    if not content:
        raise HTTPException(
            status_code=400,
            detail=f"{label} file must contain data"
        )

    return bytes(content)


@app.get("/")
def home():

    return {
        "message": "Welcome to TraceProof AI",
        "status": "API is running"
    }


@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


@app.post(
    "/upload",
    dependencies=[Depends(verify_api_key)]
)
@limiter.limit("20/minute")
async def upload_datasets(
    request: Request,
    source: UploadFile = File(...),
    target: UploadFile = File(...),
    key_column: str = Form(...),
    date_column: str = Form(...),
    amount_column: str = Form(...)
):

    key_column = key_column.strip()
    date_column = date_column.strip()
    amount_column = amount_column.strip()

    if not key_column or not date_column or not amount_column:
        raise HTTPException(
            status_code=400,
            detail="Column names cannot be blank"
        )

    try:
        source_data = await read_csv_upload(source, "Source")
        target_data = await read_csv_upload(target, "Target")

        source_df = pd.read_csv(
            BytesIO(source_data),
            dtype={key_column: "string"}
        )

        target_df = pd.read_csv(
            BytesIO(target_data),
            dtype={key_column: "string"}
        )

        cols = {
            "key": key_column,
            "date": date_column,
            "amount": amount_column
        }

        job_id = str(uuid4())
        output_dir = BASE_OUTPUT_DIR / job_id

        result = await run_in_threadpool(
            traceproof.run_analysis,
            source_df,
            target_df,
            cols,
            traceproof.Config(),
            output_dir
        )

        return {
            "message": "TraceProof analysis completed",
            "job_id": job_id,
            "results": result.to_dict()
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=400,
            detail=(
                "Unable to process datasets. "
                "Please check your CSV files and column names."
            )
        )


@app.get(
    "/history",
    dependencies=[Depends(verify_api_key)]
)
@limiter.limit("60/minute")
def get_analysis_history(request: Request):

    history = []

    if not BASE_OUTPUT_DIR.exists():
        return {
            "total": 0,
            "history": []
        }

    for job_folder in BASE_OUTPUT_DIR.iterdir():

        if not job_folder.is_dir():
            continue

        try:
            valid_job_id = str(UUID(job_folder.name))
            report_path = job_folder / "report.json"

            if not report_path.is_file():
                continue

            with report_path.open("r", encoding="utf-8") as file:
                report = json.load(file)

            initial = report.get("initial", {})
            final = report.get("final", {})

            history.append({
                "job_id": valid_job_id,
                "created_at": datetime.fromtimestamp(
                    job_folder.stat().st_mtime
                ).isoformat(timespec="seconds"),
                "verdict": report.get("verdict", "Unknown"),
                "initial_issues": initial.get("total_issues", 0),
                "remaining_issues": final.get("total_issues", 0),
                "verified_repairs": len(report.get("repairs", [])),
                "collateral_damage": report.get(
                    "collateral_damage_rows", 0
                )
            })

        except (ValueError, OSError, json.JSONDecodeError):
            continue

    history.sort(
        key=lambda item: item["created_at"],
        reverse=True
    )

    return {
        "total": len(history),
        "history": history
    }


@app.get(
    "/report/{job_id}",
    dependencies=[Depends(verify_api_key)]
)
@limiter.limit("60/minute")
def get_analysis_report(
    request: Request,
    job_id: str
):

    try:
        valid_job_id = str(UUID(job_id))
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid job ID"
        )

    report_path = BASE_OUTPUT_DIR / valid_job_id / "report.json"

    if not report_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Analysis report was not found"
        )

    try:
        with report_path.open("r", encoding="utf-8") as file:
            report = json.load(file)

        return report

    except (OSError, json.JSONDecodeError):
        raise HTTPException(
            status_code=500,
            detail="Unable to read analysis report"
        )


@app.get(
    "/download/{job_id}/{file_type}",
    dependencies=[Depends(verify_api_key)]
)
@limiter.limit("60/minute")
def download_report(
    request: Request,
    job_id: str,
    file_type: str
):

    try:
        valid_job_id = str(UUID(job_id))
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid job ID"
        )

    if file_type not in ALLOWED_DOWNLOADS:
        raise HTTPException(
            status_code=400,
            detail="Invalid download file type"
        )

    filename = ALLOWED_DOWNLOADS[file_type]

    file_path = BASE_OUTPUT_DIR / valid_job_id / filename

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Requested report was not found"
        )

    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="application/octet-stream"
    )
