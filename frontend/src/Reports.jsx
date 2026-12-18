
import { useEffect, useMemo, useState } from 'react'
import './Reports.css'
import AnalysisDetails from './AnalysisDetails'

function Reports() {
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [verdictFilter, setVerdictFilter] = useState('All')
  const [selectedJobId, setSelectedJobId] = useState(null)

  useEffect(() => {
    const fetchReports = async () => {
      try {
        const response = await fetch(
          `${import.meta.env.VITE_API_URL}/history`,
          {
            headers: {
              'X-API-Key': import.meta.env.VITE_API_KEY
            }
          }
        )

        if (!response.ok) {
          throw new Error('Unable to load reports')
        }

        const data = await response.json()
        setHistory(data.history || [])

      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    fetchReports()
  }, [])

  const downloadFiles = [
    { type: 'repaired', label: 'Repaired CSV' },
    { type: 'report_json', label: 'JSON Report' },
    { type: 'report_html', label: 'HTML Report' },
    { type: 'unexplained', label: 'Unexplained Issues CSV' }
  ]

  const handleDownload = async (jobId, fileType, label) => {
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

  const filteredReports = useMemo(() => {
    return history.filter((item) => {
      const matchesSearch = item.job_id
        .toLowerCase()
        .includes(search.toLowerCase().trim())

      const verdict = item.verdict.split(' - ')[0].toUpperCase()

      const matchesVerdict =
        verdictFilter === 'All' ||
        verdict === verdictFilter.toUpperCase()

      return matchesSearch && matchesVerdict
    })
  }, [history, search, verdictFilter])

  if (selectedJobId) {
    return (
      <AnalysisDetails
        jobId={selectedJobId}
        onBack={() => setSelectedJobId(null)}
      />
    )
  }

  return (
    <div className="reports-page">

      <header className="reports-header">
        <div>
          <h1>Reports</h1>
          <p>Access and download reports from previous analyses.</p>
        </div>

        <span className="reports-count">
          {filteredReports.length} Reports
        </span>
      </header>

      <div className="reports-filters">

        <input
          type="text"
          placeholder="Search by Job ID..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="reports-search"
        />

        <select
          value={verdictFilter}
          onChange={(e) => setVerdictFilter(e.target.value)}
          className="reports-select"
        >
          <option value="All">All Verdicts</option>
          <option value="COMPLETE">Complete</option>
          <option value="PARTIAL">Partial</option>
        </select>

      </div>

      {loading && (
        <p className="reports-message">Loading reports...</p>
      )}

      {error && (
        <p className="reports-error">{error}</p>
      )}

      {!loading && !error && filteredReports.length === 0 && (
        <div className="reports-empty">
          <h3>No reports found</h3>
          <p>Try changing your search or verdict filter.</p>
        </div>
      )}

      {!loading && !error && filteredReports.map((item) => (
        <section className="report-card" key={item.job_id}>

          <div className="report-card-header">
            <div>
              <h3>Analysis Report</h3>
              <p>{new Date(item.created_at).toLocaleString()}</p>
            </div>

            <span className="report-verdict">
              {item.verdict.split(' - ')[0]}
            </span>
          </div>

          <div className="report-details">

            <div>
              <small>Initial Issues</small>
              <strong>{item.initial_issues}</strong>
            </div>

            <div>
              <small>Remaining Issues</small>
              <strong>{item.remaining_issues}</strong>
            </div>

            <div>
              <small>Verified Repairs</small>
              <strong>{item.verified_repairs}</strong>
            </div>

          </div>

          <div className="report-actions">
            <button
              className="view-details-button"
              onClick={() => setSelectedJobId(item.job_id)}
            >
              View Details →
            </button>

            <div className="report-downloads">
              {downloadFiles.map((file) => (
                <button
                  key={file.type}
                  type="button"
                  onClick={() =>
                    handleDownload(item.job_id, file.type, file.label)
                  }
                  className="report-download-button"
                >
                  ↓ {file.label}
                </button>
              ))}
            </div>
          </div>

          <p className="report-id">
            Job ID: {item.job_id}
          </p>

        </section>
      ))}

    </div>
  )
}

export default Reports
