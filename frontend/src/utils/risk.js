export const RISK_META = {
  high:   { label: 'High Risk',   color: 'var(--risk-high)',   bg: 'var(--risk-high-bg)',   border: 'var(--risk-high-border)'   },
  medium: { label: 'Medium Risk', color: 'var(--risk-medium)', bg: 'var(--risk-medium-bg)', border: 'var(--risk-medium-border)' },
  low:    { label: 'Low Risk',    color: 'var(--risk-low)',    bg: 'var(--risk-low-bg)',    border: 'var(--risk-low-border)'   },
  info:   { label: 'Info',        color: 'var(--risk-info)',   bg: 'var(--risk-info-bg)',   border: 'var(--risk-info-border)'  },
}

export function getRiskMeta(level) {
  return RISK_META[level] ?? RISK_META.info
}

export function sortByRisk(highlights) {
  const order = { high: 0, medium: 1, low: 2, info: 3 }
  return [...highlights].sort((a, b) => (order[a.risk_level] ?? 4) - (order[b.risk_level] ?? 4))
}