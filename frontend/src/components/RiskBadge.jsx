import { getRiskMeta } from '../utils/risk'

export default function RiskBadge({ level, size = 'sm' }) {
  const { label, color, bg, border } = getRiskMeta(level)
  const pad = size === 'lg' ? '4px 12px' : '2px 8px'
  const fs = size === 'lg' ? '12px' : '10px'
  return (
    <span style={{
      display: 'inline-block',
      padding: pad,
      fontSize: fs,
      fontFamily: 'var(--font-mono)',
      fontWeight: 500,
      letterSpacing: '0.05em',
      color,
      background: bg,
      border: `1px solid ${border}`,
      borderRadius: '4px',
      whiteSpace: 'nowrap',
      textTransform: 'uppercase',
    }}>
      {label}
    </span>
  )
}