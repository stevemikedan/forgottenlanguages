export default function ProgressBar({ value, showLabel = true, height = 'h-2' }) {
  const pct = Math.round((value ?? 0) * 100)
  const clampedPct = Math.max(0, Math.min(100, pct))

  // Color gradient: red -> orange -> yellow -> green
  let barColor
  if (clampedPct >= 75) {
    barColor = 'bg-green-500'
  } else if (clampedPct >= 50) {
    barColor = 'bg-yellow-500'
  } else if (clampedPct >= 25) {
    barColor = 'bg-orange-500'
  } else {
    barColor = 'bg-red-500'
  }

  return (
    <div className="flex items-center gap-2 w-full">
      <div className={`flex-1 ${height} bg-gray-800 rounded-full overflow-hidden`}>
        <div
          className={`${height} ${barColor} rounded-full transition-all duration-500 ease-out`}
          style={{ width: `${clampedPct}%` }}
        />
      </div>
      {showLabel && (
        <span className="text-xs text-gray-400 font-mono w-10 text-right shrink-0">
          {pct}%
        </span>
      )}
    </div>
  )
}
