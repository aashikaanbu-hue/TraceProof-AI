
from fastapi import FastAPI, UploadFile, File, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import pandas as pd
from pathlib import Path
from uuid import uuid4, UUID
import json
from datetime import datetime
import traceproof
from fastapi.concurrency import run_in_threadpool
from io import BytesIO


app = FastAPI(
    title="TraceProof AI API",
    description="Data Integrity Verification and Minimal Repair Engine",
    version="1.0.0"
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

MAX_FILE_SIZE = 10 * 1024 * 1024


ALLOWED_DOWNLOADS = {
    "repaired": "repaired_target.csv",
    "report_json": "report.json",
    "report_html": "report.html",
    "unexplained": "unexplained_issues.csv"
}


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


@app.post("/upload")
async def upload_datasets(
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
            detail="Unable to process datasets. Please check your CSV files and column names."
        )


@app.get("/history")
def get_analysis_history():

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


@app.get("/report/{job_id}")
def get_analysis_report(job_id: str):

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


@app.get("/download/{job_id}/{file_type}")
def download_report(job_id: str, file_type: str):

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
