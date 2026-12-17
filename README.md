
# TraceProof AI
### Counterfactual Data Integrity Verification & Minimal Repair Engine

TraceProof AI is a Python-based data integrity verification engine designed to detect inconsistencies between source and target datasets, investigate potential causes, and apply minimal, evidence-backed repairs.

Unlike traditional data cleaning tools, TraceProof AI evaluates possible transformations, verifies their impact, and avoids modifying records when sufficient evidence is unavailable.

## Key Features

- Source-to-target dataset comparison
- Automated discrepancy detection
- Hypothesis-based error investigation
- Counterfactual repair verification
- Minimal and evidence-backed corrections
- Duplicate record detection
- Safe abstention when evidence is insufficient
- HTML investigation report generation

## How It Works

TraceProof AI follows an evidence-driven investigation workflow.

1. **Data Ingestion** – Loads source and target datasets.
2. **Data Comparison** – Identifies missing records, extra records, duplicate rows, and value mismatches.
3. **Hypothesis Generation** – Investigates possible causes of discrepancies.
4. **Counterfactual Testing** – Tests proposed corrections before accepting them.
5. **Independent Verification** – Checks whether a proposed repair improves consistency without breaking previously correct records.
6. **Minimal Repair** – Applies only verified corrections.
7. **Abstention** – Preserves unresolved records when evidence is insufficient.
8. **Reporting** – Generates investigation reports and repaired datasets.

## System Architecture

```text
       Source Dataset       Target Dataset
              |                   |
              +---------+---------+
                        |
                 Data Ingestion
                        |
                Data Comparison
                        |
              Discrepancy Detection
                        |
               Hypothesis Engine
                        |
              Counterfactual Testing
                        |
              Independent Verification
                        |
                 Decision Engine
                   /         \
             Verified       Uncertain
                |               |
          Minimal Repair     Abstain
                |               |
                +-------+-------+
                        |
                 Investigation
                     Report
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Core implementation |
| Pandas | Dataset processing and comparison |
| NumPy | Numerical calculations |
| DuckDB | Installed; advanced analytical integration planned |
| Git & GitHub | Version control and collaboration |

## Project Structure

```text
TraceProof-AI/
│
├── traceproof.py
├── .gitignore
├── README.md
└── .gitignore
```

## Current Capabilities

- Detects missing and extra records.
- Identifies amount and date mismatches.
- Detects exact duplicate records.
- Investigates systematic transformations.
- Verifies proposed repairs.
- Preserves unresolved discrepancies for human review.

## Current Validation

Tested using synthetic datasets containing both fixable and unfixable discrepancies.

Latest synthetic test:
- Initial discrepancies: 7,141
- Remaining discrepancies: 161
- Verified repair strategies: 4
- Collateral damage: 0

**Note:** These are synthetic test results, not production performance guarantees.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/aashikaanbu-hue/TraceProof-AI.git
cd TraceProof-AI
```

### 2. Install dependencies

```bash
pip install pandas numpy duckdb
```

### 3. Run TraceProof AI

```bash
python traceproof.py
```

The engine generates investigation outputs inside the `traceproof_out/` directory.

## Generated Outputs

| File | Description |
|---|---|
| `report.html` | Visual investigation report |
| `report.json` | Structured investigation results |
| `repaired_target.csv` | Dataset after verified repairs |
| `unexplained_issues.csv` | Unresolved discrepancies |

## Future Enhancements

- FastAPI backend integration
- React-based interactive dashboard
- Database connectivity
- Advanced anomaly detection
- Customizable verification rules
- Audit logs and repair history
- Real-world dataset validation

## Author

**Aashika M**

B.Tech – Artificial Intelligence and Data Science

GitHub: [aashikaanbu-hue](https://github.com/aashikaanbu-hue)
