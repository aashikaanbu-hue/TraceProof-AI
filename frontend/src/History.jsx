
import { useEffect, useState } from 'react'
import './History.css'

function History() {
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const fetchHistory = async () => {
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
          throw new Error('Unable to load analysis history')
        }

        const data = await response.json()
        setHistory(data.history || [])

      } catch (err) {
        setError(err.message)
      } finally {
        setLoading(false)
      }
    }

    fetchHistory()
  }, [])

  const handleDownload = async (jobId) => {
    try {
      const response = await fetch(
        `${import.meta.env.VITE_API_URL}/download/${jobId}/report_json`,
        {
          headers: {
            'X-API-Key': import.meta.env.VITE_API_KEY
          }
        }
      )

      if (!response.ok) {
        throw new Error('Unable to download JSON report')
      }

      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)

      const link = document.createElement('a')
      link.href = url
      link.download = `${jobId}_report.json`
      document.body.appendChild(link)
      link.click()
      link.remove()

      window.URL.revokeObjectURL(url)

    } catch (err) {
      alert(err.message)
    }
  }

  return (
    <div className="history-page">
      <header className="history-header">
        <div>
          <h1>Analysis History</h1>
          <p>View all your previous data integrity analyses.</p>
        </div>

        <span className="history-count">
          {history.length} Analyses
        </span>
      </header>

      {loading && <p className="history-message">Loading history...</p>}

      {error && <p className="history-error">{error}</p>}

      {!loading && !error && history.length === 0 && (
        <div className="history-empty">
          <h3>No analyses yet</h3>
          <p>Run your first analysis to see it here.</p>
        </div>
      )}

      {!loading && !error && history.length > 0 && (
        <div className="history-table-wrapper">
          <table className="history-table">
            <thead>
              <tr>
                <th>Date & Time</th>
                <th>Initial Issues</th>
                <th>Remaining</th>
                <th>Repairs</th>
                <th>Collateral</th>
                <th>Verdict</th>
                <th>Report</th>
              </tr>
            </thead>

            <tbody>
              {history.map((item) => (
                <tr key={item.job_id}>
                  <td>
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td>{item.initial_issues}</td>
                  <td>{item.remaining_issues}</td>
                  <td>{item.verified_repairs}</td>
                  <td>{item.collateral_damage}</td>
                  <td>
                    <span className="history-verdict">
                      {item.verdict.split(' - ')[0]}
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() => handleDownload(item.job_id)}
                      className="history-view-button"
                    >
                      View JSON
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export default History
