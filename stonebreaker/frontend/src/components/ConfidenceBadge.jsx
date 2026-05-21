export default function ConfidenceBadge({ confidence, size = 'sm' }) {
  const pct = Math.round((confidence ?? 0) * 100)

  let colorClasses
  if (confidence >= 0.85) {
    colorClasses = 'bg-green-900/50 text-green-400 border-green-700/50'
  } else if (confidence >= 0.65) {
    colorClasses = 'bg-yellow-900/50 text-yellow-400 border-yellow-700/50'
  } else if (confidence >= 0.45) {
    colorClasses = 'bg-orange-900/50 text-orange-400 border-orange-700/50'
  } else {
    colorClasses = 'bg-red-900/50 text-red-400 border-red-700/50'
  }

  const sizeClasses = size === 'sm'
    ? 'text-xs px-1.5 py-0.5'
    : 'text-sm px-2 py-1'

  return (
    <span
      className={`inline-flex items-center rounded border font-mono font-medium ${colorClasses} ${sizeClasses}`}
      title={`Confidence: ${pct}%`}
    >
      {pct}%
    </span>
  )
}
