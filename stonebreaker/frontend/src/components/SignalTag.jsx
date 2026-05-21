const SIGNAL_COLORS = {
  function:      'bg-blue-900/50 text-blue-400 border-blue-700/50',
  grammar:       'bg-purple-900/50 text-purple-400 border-purple-700/50',
  context:       'bg-green-900/50 text-green-400 border-green-700/50',
  domain:        'bg-amber-900/50 text-amber-400 border-amber-700/50',
  pattern:       'bg-pink-900/50 text-pink-400 border-pink-700/50',
  stone:         'bg-emerald-900/50 text-emerald-400 border-emerald-700/50',
  cross_variant: 'bg-cyan-900/50 text-cyan-400 border-cyan-700/50',
  manual:        'bg-gray-800 text-gray-400 border-gray-700/50',
}

export default function SignalTag({ signal }) {
  if (!signal) return null

  const colorClasses = SIGNAL_COLORS[signal] || SIGNAL_COLORS.manual

  return (
    <span
      className={`inline-flex items-center rounded-full border text-xs px-2 py-0.5 font-medium ${colorClasses}`}
    >
      {signal.replace('_', ' ')}
    </span>
  )
}
