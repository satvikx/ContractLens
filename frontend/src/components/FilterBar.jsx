import styles from './FilterBar.module.css'

const LEVELS = ['all', 'high', 'medium', 'low', 'info']
const COLORS = { high: 'var(--risk-high)', medium: 'var(--risk-medium)', low: 'var(--risk-low)', info: 'var(--risk-info)' }

export default function FilterBar({ active, onChange, counts }) {
  return (
    <div className={styles.bar}>
      {LEVELS.map((level) => {
        const count = level === 'all' ? Object.values(counts).reduce((a, b) => a + b, 0) : (counts[level] ?? 0)
        const isActive = active === level
        const color = level === 'all' ? 'var(--amber)' : COLORS[level]
        return (
          <button
            key={level}
            className={styles.btn}
            data-active={isActive}
            style={isActive ? { borderColor: color, color } : {}}
            onClick={() => onChange(level)}
          >
            <span>{level === 'all' ? 'All' : level.charAt(0).toUpperCase() + level.slice(1)}</span>
            <span className={styles.count} style={isActive ? { background: color, color: '#0f0e0c' } : {}}>{count}</span>
          </button>
        )
      })}
    </div>
  )
}