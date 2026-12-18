
import { useEffect, useState } from 'react'
import './AnalysisDetails.css'

function AnalysisDetails({ jobId, onBack }) {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const fetchReport = async () => {
      try {
        const response = await fetch(
          `${import.meta.env.VITE_API_URL}/report/${jobId}`,
          {
            headers: {
              'X-API-Key': import.meta.env.VITE_API_KEY
            }
          }
        )

        if (!response.ok) {
          throw new Error('Unable to load analysis details')
        }

        const data = await response.json()
        setReport(data)
      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    if (jobId) {
      fetchReport()
    } else {
      setError('No analysis selected')
      setLoading(false)
    }
  }, [jobId])

  const downloadFiles = [
    { type: 'repaired', label: 'Repaired CSV' },
    { type: 'report_json', label: 'JSON Report' },
    { type: 'report_html', label: 'HTML Report' },
    { type: 'unexplained', label: 'Unexplained Issues CSV' }
  ]

  const handleDownload = async (fileType, label) => {
    try {
      const response = await fetch(
        `${import.meta.env.VITE_API_URL}/download/${jobId}/${fileType}`,
        {
          headers: {
            'X-API-Key': import.meta.env.VITE_API_KEY
          }
        }
      )

      if (!response.ok) {
        throw new Error(`Unable to download ${label}`)
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)

      const link = document.createElement('a')
      link.href = url
      link.download = `${jobId}_${fileType}`
      document.body.appendChild(link)
      link.click()
      link.remove()

      window.URL.revokeObjectURL(url)

    } catch (err) {
      alert(err.message)
    }
  }

  if (loading) {
    return <div className="details-message">Loading analysis details...</div>
  }

  if (error || !report) {
    return (
      <div className="details-error">
        <p>{error || 'Report not found'}</p>
        <button onClick={onBack}>Back</button>
      </div>
    )
  }

  const verdict = report.verdict.split(' - ')[0]

  const formatNumber = (value) =>
    Number(value || 0).toLocaleString('en-IN')

  return (
    <div className="analysis-details">

      <button className="details-back" onClick={onBack}>
        ← Back to Reports
      </button>

      <header className="details-header">
        <div>
          <h1>Analysis Details</h1>
          <p>Complete data integrity investigation report.</p>
        </div>

        <span className={`details-verdict ${verdict.toLowerCase()}`}>
          {verdict}
        </span>
      </header>

      <section className="details-summary">

        <div className="details-card">
          <small>Source Rows</small>
          <h2>{formatNumber(report.source_rows)}</h2>
        </div>

        <div className="details-card">
          <small>Target Rows</small>
          <h2>{formatNumber(report.target_rows)}</h2>
        </div>

        <div className="details-card">
          <small>Initial Issues</small>
          <h2>{formatNumber(report.initial.total_issues)}</h2>
        </div>

        <div className="details-card">
          <small>Remaining Issues</small>
          <h2>{formatNumber(report.final.total_issues)}</h2>
        </div>

        <div className="details-card">
          <small>Verified Repairs</small>
          <h2>{report.repairs.length}</h2>
        </div>

        <div className="details-card">
          <small>Collateral Damage</small>
          <h2 className={report.collateral_damage_rows === 0 ? 'success-text' : 'danger-text'}>
            {formatNumber(report.collateral_damage_rows)}
          </h2>
        </div>

      </section>

      <section className="details-panel">
        <h2>Issue Comparison</h2>

        <div className="comparison-table">
          <div className="comparison-row comparison-heading">
            <span>Issue Type</span>
            <span>Initial</span>
            <span>Remaining</span>
          </div>

          {[
            ['Missing in Target', 'missing_in_target'],
            ['Extra in Target', 'extra_in_target'],
            ['Amount Mismatch', 'amount_mismatch'],
            ['Date Mismatch', 'date_mismatch'],
            ['Duplicate Rows', 'duplicate_rows']
          ].map(([label, key]) => (
            <div className="comparison-row" key={key}>
              <span>{label}</span>
              <span>{formatNumber(report.initial[key])}</span>
              <span>{formatNumber(report.final[key])}</span>
            </div>
          ))}

          <div className="comparison-row total-row">
            <span>Total Issues</span>
            <span>{formatNumber(report.initial.total_issues)}</span>
            <span>{formatNumber(report.final.total_issues)}</span>
          </div>
        </div>
      </section>

      <section className="details-panel">
        <h2>Verified Repair Breakdown</h2>

        {report.repairs.map((repair) => (
          <div className="repair-item" key={repair.step}>

            <div className="repair-top">
              <div>
                <span className="repair-step">STEP {repair.step}</span>
                <h3>{repair.hypothesis}</h3>
                <p>{repair.scope}</p>
              </div>

              <span className="confidence">
                {(repair.confidence * 100).toFixed(0)}% Confidence
              </span>
            </div>

            <p className="repair-description">
              {repair.description}
            </p>

            <div className="repair-stats">
              <div>
                <small>Rows Changed</small>
                <strong>{formatNumber(repair.rows_changed)}</strong>
              </div>

              <div>
                <small>Issues Reduced</small>
                <strong>{formatNumber(repair.gain)}</strong>
              </div>

              <div>
                <small>Collateral</small>
                <strong>{formatNumber(repair.collateral)}</strong>
              </div>
            </div>

            <div className="constraint-list">
              {Object.entries(repair.constraints || {}).map(([key, value]) => (
                <span key={key} className={value ? 'constraint-pass' : 'constraint-fail'}>
                  {value ? '✓' : '✕'} {key.replaceAll('_', ' ')}
                </span>
              ))}
            </div>

          </div>
        ))}
      </section>

      <section className="details-panel">
        <h2>Unexplained Issues</h2>

        {Object.entries(report.unexplained || {}).map(([key, item]) => (
          <div className="unexplained-item" key={key}>
            <div className="unexplained-heading">
              <h3>{key.replaceAll('_', ' ')}</h3>
              <span>{formatNumber(item.count)} issues</span>
            </div>

            <p>{item.reason}</p>

            <small>Sample Keys</small>
            <div className="sample-keys">
              {(item.sample || []).map((sample) => (
                <span key={sample}>{sample}</span>
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="details-panel execution-panel">
        <h2>Execution Summary</h2>

        <div className="execution-grid">
          <div>
            <small>Execution Time</small>
            <strong>{Number(report.seconds).toFixed(2)} seconds</strong>
          </div>

          <div>
            <small>Initial Total Gap</small>
            <strong>{Number(report.initial.total_gap).toLocaleString('en-IN')}</strong>
          </div>

          <div>
            <small>Final Total Gap</small>
            <strong>{Number(report.final.total_gap).toLocaleString('en-IN')}</strong>
          </div>

          <div>
            <small>Rejected Hypotheses</small>
            <strong>{report.rejected_hypotheses?.length || 0}</strong>
          </div>
        </div>
      </section>

      <section className="details-panel">
        <h2>Download Reports</h2>

        <div className="details-downloads">
          {downloadFiles.map((file) => (
            <button
              key={file.type}
              className="details-download-button"
              onClick={() => handleDownload(file.type, file.label)}
            >
              ↓ {file.label}
            </button>
          ))}
        </div>
      </section>

    </div>
  )
}

export default AnalysisDetails
