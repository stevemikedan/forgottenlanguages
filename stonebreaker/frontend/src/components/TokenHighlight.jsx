export default function TokenHighlight({ token, mapping, confidence, onClick }) {
  let classes = 'token-highlight inline px-0.5 py-px rounded cursor-pointer transition-colors font-mono text-sm'

  if (mapping) {
    if (confidence >= 0.8) {
      classes += ' bg-green-900/30 text-green-300 hover:bg-green-900/50'
    } else if (confidence >= 0.5) {
      classes += ' bg-yellow-900/30 text-yellow-300 hover:bg-yellow-900/50'
    } else {
      classes += ' bg-orange-900/30 text-orange-300 hover:bg-orange-900/50'
    }
  } else {
    classes += ' text-gray-500 underline decoration-dashed decoration-gray-600 hover:text-gray-300 hover:bg-gray-800/50'
  }

  const handleClick = (e) => {
    e.stopPropagation()
    if (onClick) {
      onClick({ token, mapping, confidence })
    }
  }

  return (
    <span
      className={classes}
      onClick={handleClick}
      title={mapping ? `${token} -> ${mapping} (${Math.round((confidence || 0) * 100)}%)` : `${token} (unmapped)`}
    >
      {token}
    </span>
  )
}
