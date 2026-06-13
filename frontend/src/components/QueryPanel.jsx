import { useState } from 'react'
import { Send, Loader2, MessageSquare } from 'lucide-react'
import ClauseCard from './ClauseCard'
import styles from './QueryPanel.module.css'
import { queryContract } from '../api/client'

export default function QueryPanel({ documentId }) {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  async function submit() {
    if (!question.trim() || loading) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const data = await queryContract(documentId, question.trim())
      setResult(data)
    } catch (e) {
      setError(e.response?.data?.detail || e.message)
    } finally {
      setLoading(false)
    }
  }

  function onKey(e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() }
  }

  const SUGGESTIONS = [
    'What are the termination clauses?',
    'Summarise the liability limitations',
    'Are there any auto-renewal provisions?',
    'What are the payment terms?',
  ]

  return (
    <div className={styles.panel}>
      <h3 className={styles.heading}>
        <MessageSquare size={15} /> Ask About This Contract
      </h3>

      <div className={styles.inputRow}>
        <textarea
          className={styles.input}
          placeholder="e.g. What is the liability cap?"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={onKey}
          rows={2}
          disabled={loading}
        />
        <button className={styles.send} onClick={submit} disabled={loading || !question.trim()}>
          {loading ? <Loader2 size={16} className={styles.spin} /> : <Send size={16} />}
        </button>
      </div>

      {!result && !loading && (
        <div className={styles.suggestions}>
          {SUGGESTIONS.map((s) => (
            <button key={s} className={styles.chip} onClick={() => setQuestion(s)}>{s}</button>
          ))}
        </div>
      )}

      {error && <p className={styles.error}>{error}</p>}

      {result && (
        <div className={styles.result}>
          <div className={styles.answer}>
            <span className={styles.answerLabel}>Answer</span>
            <p>{result.answer}</p>
          </div>
          {result.source_clauses?.length > 0 && (
            <div className={styles.clauses}>
              <span className={styles.answerLabel}>Relevant Clauses</span>
              {result.source_clauses.map((c, i) => <ClauseCard key={i} clause={c} index={i} />)}
            </div>
          )}
        </div>
      )}
    </div>
  )
}