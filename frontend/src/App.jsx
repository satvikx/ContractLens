import { useState } from 'react'
import { Scale, Loader2, AlertCircle, RotateCcw } from 'lucide-react'
import UploadZone from './components/UploadZone'
import SummaryPanel from './components/SummaryPanel'
import ClauseCard from './components/ClauseCard'
import FilterBar from './components/FilterBar'
import QueryPanel from './components/QueryPanel'
import { uploadContract, analyseContract } from './api/client'
import { sortByRisk } from './utils/risk'
import styles from './App.module.css'

export default function App() {
  const [step, setStep] = useState('upload')   // 'upload' | 'analysing' | 'done' | 'error'
  const [uploadProgress, setUploadProgress] = useState(0)
  const [uploadLoading, setUploadLoading] = useState(false)
  const [analysisLoading, setAnalysisLoading] = useState(false)
  const [docInfo, setDocInfo] = useState(null)    // upload response
  const [result, setResult] = useState(null)      // analysis result
  const [error, setError] = useState(null)
  const [filter, setFilter] = useState('all')
  const [activeTab, setActiveTab] = useState('clauses') // 'clauses' | 'query'

  async function handleUpload(file) {
    setUploadLoading(true)
    setUploadProgress(0)
    setError(null)
    try {
      const info = await uploadContract(file, setUploadProgress)
      setDocInfo(info)
      setStep('analysing')
      setAnalysisLoading(true)
      const analysis = await analyseContract(info.document_id)
      setResult(analysis)
      setStep('done')
    } catch (e) {
      setError(e.response?.data?.detail || e.message || 'An error occurred.')
      setStep('error')
    } finally {
      setUploadLoading(false)
      setAnalysisLoading(false)
    }
  }

  function reset() {
    setStep('upload')
    setDocInfo(null)
    setResult(null)
    setError(null)
    setFilter('all')
    setUploadProgress(0)
  }

  const highlights = result ? sortByRisk(result.highlights) : []
  const filtered = filter === 'all' ? highlights : highlights.filter((h) => h.risk_level === filter)
  const counts = highlights.reduce((acc, h) => { acc[h.risk_level] = (acc[h.risk_level] ?? 0) + 1; return acc }, {})

  return (
    <div className={styles.app}>
      {/* ── Header ── */}
      <header className={styles.header}>
        <div className={styles.logo}>
          <Scale size={18} />
          <span className={styles.logoText}>ContractLens</span>
          <span className={styles.logoBadge}>AI</span>
        </div>
        {step !== 'upload' && (
          <button className={styles.reset} onClick={reset}>
            <RotateCcw size={13} /> New Document
          </button>
        )}
      </header>

      {/* ── Main ── */}
      <main className={styles.main}>

        {/* Upload */}
        {(step === 'upload') && (
          <div className={styles.centered}>
            <div className={styles.hero}>
              <h1 className={styles.heroTitle}>Contract Risk Analysis</h1>
              <p className={styles.heroSub}>Upload a PDF contract to identify risky clauses, liability traps, and key provisions — powered by AI.</p>
            </div>
            <UploadZone onUploaded={handleUpload} loading={uploadLoading} progress={uploadProgress} />
          </div>
        )}

        {/* Analysing */}
        {step === 'analysing' && (
          <div className={styles.analysing}>
            <Loader2 size={32} className={styles.bigSpin} />
            <h2 className={styles.analysisTitle}>Analysing Contract…</h2>
            <p className={styles.analysisSub}>
              Reading {docInfo?.total_pages} pages of <em>{docInfo?.filename}</em> for risk clauses.
            </p>
            <p className={styles.analysisHint}>This may take 30–90 seconds depending on document size.</p>
          </div>
        )}

        {/* Error */}
        {step === 'error' && (
          <div className={styles.errorState}>
            <AlertCircle size={28} />
            <h3>Analysis Failed</h3>
            <p>{error}</p>
            <button className={styles.retryBtn} onClick={reset}>Try Again</button>
          </div>
        )}

        {/* Done */}
        {step === 'done' && result && (
          <div className={styles.results}>
            <SummaryPanel result={result} />

            <div className={styles.tabs}>
              <button className={styles.tab} data-active={activeTab === 'clauses'} onClick={() => setActiveTab('clauses')}>
                Clause Highlights ({highlights.length})
              </button>
              <button className={styles.tab} data-active={activeTab === 'query'} onClick={() => setActiveTab('query')}>
                Ask a Question
              </button>
            </div>

            {activeTab === 'clauses' && (
              <div className={styles.clauseSection}>
                <FilterBar active={filter} onChange={setFilter} counts={counts} />
                {filtered.length === 0 ? (
                  <p className={styles.empty}>No clauses match this filter.</p>
                ) : (
                  <div className={styles.clauseList}>
                    {filtered.map((c, i) => <ClauseCard key={i} clause={c} index={i} />)}
                  </div>
                )}
              </div>
            )}

            {activeTab === 'query' && (
              <QueryPanel documentId={result.document_id} />
            )}
          </div>
        )}
      </main>
    </div>
  )
}