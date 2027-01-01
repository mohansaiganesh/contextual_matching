import { checklist } from './filters.js'

function result({ id, found, missing }) {
  if (id === 'exclude') return found.length > 0 ? `Has ${found.join(', ')}` : 'Has none of them'
  return [
    found.length > 0 && `Has ${found.join(', ')}`,
    missing.length > 0 && `Missing ${missing.join(', ')}`,
  ]
    .filter(Boolean)
    .join('. ')
}

/** Every keyword of the filters, and whether the opened resume has it. */
export default function Checklist({ check, filters }) {
  return (
    <ul className="checklist">
      {checklist(check, filters).map((field) => (
        <li key={field.id}>
          <span className="quiet">{field.name}</span>
          <span>{result(field)}</span>
        </li>
      ))}
    </ul>
  )
}
