
import { useEffect, useState } from 'react'
import './App.css'
import Upload from './Upload'
import History from './History'
import Reports from './Reports'

function App() {
  const [activePage, setActivePage] = useState('Dashboard')

  const [history, setHistory] = useState([])
  const [apiStatus, setApiStatus] = useState('Checking...')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const apiUrl = import.meta.env.VITE_API_URL
        const apiKey = import.meta.env.VITE_API_KEY

        const [historyResponse, healthResponse] = await Promise.all([
          fetch(`${apiUrl}/history`, {
            headers: {
              'X-API-Key': apiKey
            }
          }),
          fetch(`${apiUrl}/health`)
        ])

        if (!historyResponse.ok || !healthResponse.ok) {
          throw new Error('API connection failed')
        }

        const historyData = await historyResponse.json()
        const healthData = await healthResponse.json()

        setHistory(historyData.history || [])

        setApiStatus(
          healthData.status === 'healthy' ? 'Online' : 'Offline'
        )

      } catch (error) {
        console.error('Dashboard loading error:', error)
        setApiStatus('Offline')
      } finally {
        setLoading(false)
      }
    }

    fetchDashboardData()
  }, [])

  const totalAnalyses = history.length

  const totalVerifiedRepairs = history.reduce(
    (total, item) => total + (item.verified_repairs || 0),
    0
  )

  const latestAnalysis = history[0]

  const issuesDetected = latestAnalysis
    ? latestAnalysis.initial_issues
    : 0

  return (
    <div className="app">

      <aside className="sidebar">
        <h2>TraceProof <span>AI</span></h2>
        <p className="tagline">DATA INTEGRITY ENGINE</p>

        <nav>
          <p
            className={activePage === 'Dashboard' ? 'active' : ''}
            onClick={() => setActivePage('Dashboard')}
          >
            Dashboard
          </p>

          <p
            className={activePage === 'New Analysis' ? 'active' : ''}
            onClick={() => setActivePage('New Analysis')}
          >
            New Analysis
          </p>

          <p
            className={activePage === 'Analysis History' ? 'active' : ''}
            onClick={() => setActivePage('Analysis History')}
          >
            Analysis History
          </p>

          <p
            className={activePage === 'Reports' ? 'active' : ''}
            onClick={() => setActivePage('Reports')}
          >
            Reports
          </p>
        </nav>

        <div className="sidebar-bottom">
          <p>TraceProof AI</p>
          <small>Counterfactual Data Verification</small>
        </div>
      </aside>

      <main className="main-content">

        {activePage === 'New Analysis' ? (
          <Upload />

        ) : activePage === 'Analysis History' ? (
          <History />

        ) : activePage === 'Reports' ? (
          <Reports />

        ) : activePage === 'Dashboard' ? (
          <>

            <header>
              <div>
                <h1>Dashboard</h1>
                <p>Welcome to your data integrity workspace.</p>
              </div>

              <span className="status">
                ● System {apiStatus}
              </span>
            </header>

            <section className="welcome">
              <div>
                <p className="eyebrow">
                  INTELLIGENT DATA VERIFICATION
                </p>

                <h2>
                  Trust your data.<br />
                  Verify every change.
                </h2>

                <p>
                  Detect discrepancies, investigate their causes,
                  and apply only verified minimal repairs.
                </p>

                <button
                  onClick={() => setActivePage('New Analysis')}
                >
                  + New Analysis
                </button>
              </div>

              <div className="welcome-icon">TP</div>
            </section>

            <section className="stats">

              <div className="stat-card">
                <p>Total Analyses</p>
                <h2>{loading ? '--' : totalAnalyses}</h2>
                <small>Analysis history</small>
              </div>

              <div className="stat-card">
                <p>Verified Repairs</p>
                <h2>{loading ? '--' : totalVerifiedRepairs}</h2>
                <small>Confirmed corrections</small>
              </div>

              <div className="stat-card">
                <p>Issues Detected</p>
                <h2>{loading ? '--' : issuesDetected}</h2>
                <small>Latest analysis</small>
              </div>

              <div className="stat-card">
                <p>System Status</p>

                <h2 className={apiStatus === 'Online' ? 'online' : ''}>
                  {apiStatus}
                </h2>

                <small>API connection status</small>
              </div>

            </section>

            <section className="bottom-section">

              <div className="panel">
                <h3>Start an Analysis</h3>

                <p>
                  Compare two datasets and investigate their differences.
                </p>

                <button
                  className="secondary-button"
                  onClick={() => setActivePage('New Analysis')}
                >
                  Upload Datasets →
                </button>
              </div>

              <div className="panel">
                <h3>How TraceProof Works</h3>
                <p>01 — Compare source and target datasets</p>
                <p>02 — Investigate discrepancies</p>
                <p>03 — Verify candidate repairs</p>
                <p>04 — Generate reports</p>
              </div>

            </section>

          </>

        ) : null}

      </main>
    </div>
  )
}

export default App
