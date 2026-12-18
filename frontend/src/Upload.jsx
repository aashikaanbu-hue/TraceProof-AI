
import { useState } from 'react'
import './Upload.css'

function Upload() {
  const [source, setSource] = useState(null)
  const [target, setTarget] = useState(null)

  const [keyColumn, setKeyColumn] = useState('order_id')
  const [dateColumn, setDateColumn] = useState('order_date')
  const [amountColumn, setAmountColumn] = useState('amount')

  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const apiUrl = import.meta.env.VITE_API_URL
  const apiKey = import.meta.env.VITE_API_KEY

  const handleAnalyze = async () => {
    if (!source || !target) {
      setError('Please select both CSV files.')
      return
    }

    if (!keyColumn.trim() || !dateColumn.trim() || !amountColumn.trim()) {
      setError('Please enter all three column names.')
      return
    }

    setLoading(true)
    setResult(null)
    setError('')

    const formData = new FormData()

    formData.append('source', source)
    formData.append('target', target)
    formData.append('key_column', keyColumn.trim())
    formData.append('date_column', dateColumn.trim())
    formData.append('amount_column', amountColumn.trim())

    try {
      const response = await fetch(
        `${apiUrl}/upload`,
        {
          method: 'POST',
          headers: {
            'X-API-Key': apiKey
          },
          body: formData
        }
      )

      const data = await response.json()

      if (!response.ok) {
        throw new Error(data.detail || 'Analysis failed.')
      }

      setResult(data)

    } catch (err) {
      setError(err.message || 'Unable to connect to TraceProof API.')
    } finally {
      setLoading(false)
    }
  }

  const handleDownload = async (fileType, filename) => {
    try {
      const response = await fetch(
        `${apiUrl}/download/${result.job_id}/${fileType}`,
        {
          headers: {
            'X-API-Key': apiKey
          }
        }
      )

      if (!response.ok) {
        throw new Error(`Unable to download ${filename}`)
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)

      const link = document.createElement('a')
      link.href = url
      link.download = filename
      document.body.appendChild(link)
      link.click()
      link.remove()

      window.URL.revokeObjectURL(url)

    } catch (err) {
      alert(err.message)
    }
  }

  const analysis = result?.results

  const verifiedRepairs = analysis?.repairs?.length ?? 0

  const abstainedIssues = analysis?.unexplained
    ? Object.values(analysis.unexplained).reduce(
        (total, issue) => total + (issue.count || 0),
        0
      )
    : 0

  const downloadFiles = [
    {
      type: 'repaired',
      name: 'Repaired Dataset',
      filename: 'repaired_target.csv'
    },
    {
      type: 'report_json',
      name: 'JSON Report',
      filename: 'report.json'
    },
    {
      type: 'report_html',
      name: 'HTML Report',
      filename: 'report.html'
    },
    {
      type: 'unexplained',
      name: 'Unexplained Issues',
      filename: 'unexplained_issues.csv'
    }
  ]

  return (
    <div className="upload-page">

      <div className="upload-heading">
        <p className="upload-eyebrow">DATA VERIFICATION</p>
        <h1>New Analysis</h1>
        <p>Upload your datasets to identify and investigate discrepancies.</p>
      </div>

      <div className="upload-card">

        <h2>Upload Datasets</h2>

        <p className="upload-description">
          Select your original source dataset and the target dataset to compare.
        </p>

        <div className="file-grid">

          <div className="file-box">
            <h3>Source Dataset</h3>
            <p>Original / Reference CSV file</p>

            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                setSource(e.target.files?.[0] || null)
                setResult(null)
                setError('')
              }}
            />

            {source && <small>{source.name}</small>}
          </div>

          <div className="file-box">
            <h3>Target Dataset</h3>
            <p>Dataset to investigate</p>

            <input
              type="file"
              accept=".csv"
              onChange={(e) => {
                setTarget(e.target.files?.[0] || null)
                setResult(null)
                setError('')
              }}
            />

            {target && <small>{target.name}</small>}
          </div>

        </div>

        <div className="column-section">

          <h2>Column Mapping</h2>
          <p>Identify the important columns in both datasets.</p>

          <label>Key Column</label>
          <input
            type="text"
            value={keyColumn}
            onChange={(e) => setKeyColumn(e.target.value)}
          />

          <label>Date Column</label>
          <input
            type="text"
            value={dateColumn}
            onChange={(e) => setDateColumn(e.target.value)}
          />

          <label>Amount Column</label>
          <input
            type="text"
            value={amountColumn}
            onChange={(e) => setAmountColumn(e.target.value)}
          />

        </div>

        <button
          className="analyze-button"
          disabled={!source || !target || loading}
          onClick={handleAnalyze}
        >
          {loading ? 'Analyzing...' : 'Analyze Datasets →'}
        </button>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

      </div>

      {result && (
        <div className="results-card">

          <p className="upload-eyebrow">ANALYSIS COMPLETED</p>
          <h2>Analysis Results</h2>

          <p>{result.message}</p>

          <p>
            <strong>Job ID:</strong> {result.job_id}
          </p>

          <div className="results-grid">

            <div>
              <h3>{verifiedRepairs}</h3>
              <small>Verified Repairs</small>
            </div>

            <div>
              <h3>{abstainedIssues}</h3>
              <small>Abstained Issues</small>
            </div>

            <div>
              <h3>{analysis?.collateral_damage_rows ?? 0}</h3>
              <small>Collateral Damage</small>
            </div>

          </div>

          <h3>Issue Comparison</h3>

          <div className="results-grid">
            <div>
              <h3>{analysis?.initial?.total_issues ?? '—'}</h3>
              <small>Initial Issues</small>
            </div>

            <div>
              <h3>{analysis?.final?.total_issues ?? '—'}</h3>
              <small>Remaining Issues</small>
            </div>
          </div>

          <h3>Verdict</h3>
          <p>{analysis?.verdict ?? 'Not available'}</p>

          <h3>Verified Repair Breakdown</h3>

          <div className="repair-list">
            {analysis?.repairs?.map((repair) => (
              <div className="repair-item" key={repair.step}>
                <div>
                  <strong>{repair.hypothesis}</strong>
                  <p>{repair.scope}</p>
                  <small>{repair.description}</small>
                </div>

                <div className="repair-stats">
                  <strong>{repair.rows_changed}</strong>
                  <small>Rows changed</small>
                  <span>
                    {(repair.confidence * 100).toFixed(0)}% confidence
                  </span>
                </div>
              </div>
            ))}
          </div>

          <h3>Unexplained Issues Breakdown</h3>

          <div className="repair-list">
            {Object.entries(analysis?.unexplained || {}).map(
              ([issueName, issue]) => (
                <div className="repair-item" key={issueName}>
                  <div>
                    <strong>{issueName.replaceAll('_', ' ')}</strong>
                    <p>{issue.reason}</p>
                  </div>

                  <div className="repair-stats">
                    <strong>{issue.count}</strong>
                    <small>Issues</small>
                  </div>
                </div>
              )
            )}
          </div>

          <h3>Download Reports</h3>

          <p>Download the generated analysis files for further review.</p>

          <div className="download-grid">
            {downloadFiles.map((file) => (
              <button
                key={file.type}
                type="button"
                className="download-button"
                onClick={() => handleDownload(file.type, file.filename)}
              >
                ↓ {file.name}
              </button>
            ))}
          </div>

          <h3>Complete Analysis Response</h3>

          <pre className="result-json">
            {JSON.stringify(analysis, null, 2)}
          </pre>

          <p className="result-path">
            Output directory: {result.output_directory}
          </p>

        </div>
      )}

    </div>
  )
}

export default Upload
