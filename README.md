
# TraceProof AI
### Counterfactual Data Integrity Verification & Minimal Repair Engine

TraceProof AI is an evidence-driven data integrity platform that detects inconsistencies between source and target datasets, investigates potential causes, and applies only independently verified, minimal corrections.

Unlike conventional data-cleaning tools that blindly modify suspicious records, TraceProof AI tests proposed transformations, evaluates their impact, and abstains when sufficient evidence is unavailable.

**Core principle: Repair only what can be verified. Preserve everything else.**

---

## Key Features

- Source-to-target dataset comparison
- Automated discrepancy detection
- Hypothesis-based error investigation
- Counterfactual repair verification
- Minimal, evidence-backed corrections
- Duplicate record detection
- Safe abstention when evidence is insufficient
- Collateral damage tracking
- Interactive React dashboard
- FastAPI-based REST API
- Analysis history and detailed reports
- Downloadable investigation outputs

---

## How It Works

TraceProof AI follows an evidence-driven investigation workflow.

1. **Data Ingestion** – Loads source and target datasets.
2. **Data Comparison** – Identifies missing records, extra records, duplicates, and value mismatches.
3. **Hypothesis Generation** – Investigates possible causes of discrepancies.
4. **Counterfactual Testing** – Tests proposed transformations on isolated data.
5. **Independent Verification** – Evaluates whether proposed repairs improve consistency without damaging correct records.
6. **Minimal Repair** – Applies only verified corrections.
7. **Abstention** – Preserves unresolved discrepancies when evidence is insufficient.
8. **Reporting** – Generates structured reports and repaired datasets.

---

## System Architecture

```text
              React Frontend
                    |
                    v
              FastAPI Backend
                    |
                    v
           Data Ingestion Layer
                    |
                    v
          TraceProof Core Engine
                    |
          +---------+---------+
          |                   |
          v                   v
    Hypothesis Engine   Data Comparison
          |                   |
          +---------+---------+
                    |
                    v
          Counterfactual Testing
                    |
                    v
          Independent Verification
                    |
                    v
               Decision Engine
               /           \
              v             v
       Verified Repair   Abstention
              |             |
              +------+------+
                     |
                     v
             Investigation Reports
                     |
                     v
             Analysis History
```

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core engine |
| Pandas | Dataset processing |
| NumPy | Numerical calculations |
| DuckDB | Analytical database library |
| FastAPI | REST API backend |
| React | Interactive frontend |
| Vite | Frontend development and build |
| CSS | Dashboard styling |
| Pytest | Automated testing |
| HTTPX | API testing |
| Git & GitHub | Version control |

---

## Application Screenshots

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Upload and Analysis
![Upload and Analysis](screenshots/upload-analysis.png)

### Analysis History
![History](screenshots/history.png)

### Detailed Reports
![Report Details](screenshots/report-details.png)

---

## Application Modules

### 1. Dashboard
- Total analyses performed
- Verified repairs
- Latest detected issues
- API health status

### 2. Data Upload & Analysis
- Upload source and target CSV files
- Configure key, date, and amount columns
- Run automated integrity analysis
- View repair and abstention results

### 3. Analysis History
- Browse previous analysis jobs
- View verdicts and issue summaries
- Track verified repairs and collateral damage

### 4. Detailed Reports
- Inspect individual analysis results
- Compare initial and remaining discrepancies
- Review verified repairs and unexplained issues

### 5. Report Downloads

Four downloadable output formats:

- `repaired_target.csv`
- `report.json`
- `report.html`
- `unexplained_issues.csv`

---

## Project Structure

```text
TraceProof/
│
├── api.py
├── traceproof.py
├── tests/
│   ├── test_api.py
│   └── test_engine.py
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── Upload.jsx
│   │   ├── History.jsx
│   │   └── ...
│   ├── package.json
│   └── vite.config.js
│
├── traceproof_out/
├── .gitignore
└── README.md
```

---

## Installation & Setup

### Prerequisites

- Python 3.12
- Node.js and npm
- Git

### 1. Clone the repository

```bash
git clone https://github.com/aashikaanbu-hue/TraceProof-AI.git
cd TraceProof-AI
```

### 2. Install Python dependencies

```bash
pip install pandas numpy duckdb fastapi uvicorn python-multipart pytest httpx
```

### 3. Start the backend

From the project root:

```bash
python -m uvicorn api:app --reload
```

Backend:
`http://127.0.0.1:8000`

API documentation:
`http://127.0.0.1:8000/docs`

### 4. Configure the frontend

Open the `frontend` directory and create a `.env` file:

```env
VITE_API_URL=http://127.0.0.1:8000
```

### 5. Install frontend dependencies

```bash
cd frontend
npm install
```

### 6. Start the frontend

```bash
npm run dev
```

Frontend:
`http://localhost:5173`

---

## Automated Testing

Run all backend and engine tests from the project root:

```bash
python -m pytest tests/ -v
```

Current validation:

- 25 automated tests passing
- API endpoint tests
- Upload validation tests
- Report download tests
- Core engine tests
- Repair verification tests

Build the frontend:

```bash
cd frontend
npm run build
```

---

## Synthetic Validation Results

TraceProof AI was tested using synthetic datasets containing both systematic and isolated discrepancies.

| Metric | Result |
|---|---:|
| Initial discrepancies | 7,141 |
| Remaining discrepancies | 161 |
| Verified repair strategies | 4 |
| Collateral damage | 0 |

**Verdict:** PARTIAL

Unresolved discrepancies were preserved for human review rather than being automatically modified.

*These are results from synthetic validation, not production performance guarantees.*

---

## Engineering Principles

- Evidence-driven repair decisions
- Counterfactual verification
- Minimal data modification
- Independent validation
- Safe abstention
- Transparency and auditability

---

## Future Enhancements

- Authentication and role-based access control
- Database-backed analysis history
- Deployment and cloud integration
- Advanced anomaly detection
- Custom verification rules
- Improved audit logging
- Validation using diverse real-world datasets

---

## Author

**Aashika M**

B.Tech – Artificial Intelligence and Data Science

GitHub: [aashikaanbu-hue](https://github.com/aashikaanbu-hue)

---

*TraceProof AI — Trust data repairs only when the evidence supports them.*
