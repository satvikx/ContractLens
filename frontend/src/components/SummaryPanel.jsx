import { ShieldAlert, ShieldCheck, Shield, FileText } from 'lucide-react'
import RiskBadge from './RiskBadge'
import styles from './SummaryPanel.module.css'

const ICONS = {
  high: ShieldAlert,
  medium: Shield,
  low: ShieldCheck,
  info: Shield,
}

export default function SummaryPanel({ result }) {
  const Icon = ICONS[result.overall_risk] ?? Shield
  const counts = { high: 0, medium: 0, low: 0, info: 0 }
  result.highlights.forEach((h) => { counts[h.risk_level] = (counts[h.risk_level] ?? 0) + 1 })

  return (
    <div className={styles.panel}>
      <div className={styles.header}>
        <Icon size={20} className={styles[result.overall_risk]} />
        <div>
          <h2 className={styles.filename}>{result.filename}</h2>
          <div className={styles.meta}>
            <FileText size={12} />
            <span>{result.total_pages} pages</span>
            <span>·</span>
            <RiskBadge level={result.overall_risk} size="sm" />
          </div>
        </div>
      </div>

      <p className={styles.summary}>{result.summary}</p>

      <div className={styles.stats}>
        {Object.entries(counts).filter(([, v]) => v > 0).map(([level, count]) => (
          <div key={level} className={styles.stat}>
            <span className={styles.statNum} data-level={level}>{count}</span>
            <span className={styles.statLabel}>{level}</span>
          </div>
        ))}
      </div>
    </div>
  )
}