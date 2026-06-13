import { useState } from 'react'
import { ChevronDown, ChevronUp, FileText } from 'lucide-react'
import RiskBadge from './RiskBadge'
import { getRiskMeta } from '../utils/risk'
import styles from './ClauseCard.module.css'

export default function ClauseCard({ clause, index }) {
  const [expanded, setExpanded] = useState(false)
  const { color, border, bg } = getRiskMeta(clause.risk_level)

  return (
    <div className={styles.card} style={{ borderLeftColor: color }}>
      <div className={styles.top} onClick={() => setExpanded(!expanded)}>
        <div className={styles.topLeft}>
          <span className={styles.idx} style={{ color }}>{String(index + 1).padStart(2, '0')}</span>
          <div className={styles.typeLine}>
            <span className={styles.type}>{clause.risk_type}</span>
            {clause.page && (
              <span className={styles.page}>
                <FileText size={10} /> p.{clause.page}
              </span>
            )}
          </div>
        </div>
        <div className={styles.topRight}>
          <RiskBadge level={clause.risk_level} />
          <button className={styles.toggle}>
            {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
        </div>
      </div>

      {/* Highlighted clause text - always visible */}
      <div className={styles.clauseText} style={{ background: bg, borderColor: border }}>
        <span className={styles.quoteMark}>&ldquo;</span>
        <p>{clause.text}</p>
      </div>

      {expanded && (
        <div className={styles.explanation}>
          <span className={styles.explLabel}>Analysis</span>
          <p>{clause.explanation}</p>
        </div>
      )}
    </div>
  )
}