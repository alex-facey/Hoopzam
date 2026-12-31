import { SHORTEST, movePart } from './partRange.js'

export { SHORTEST }

export default function PartPicker({ seconds, part, onChange, onWhole }) {
  const handles = [['from', 'Start of the part to search'], ['to', 'End of the part to search']]
  const move = (moved) => (event) => onChange(movePart(part, moved, Number(event.target.value), seconds), moved)

  return (
    <div className="part">
      <p>{onWhole ? `Search ${part.from.toFixed(1)} to ${part.to.toFixed(1)} s` : 'Search the whole clip'}{onWhole && <button type="button" onClick={onWhole}>Whole clip</button>}</p>
      <div style={{ '--from': `${(100 * part.from) / seconds}%`, '--to': `${(100 * part.to) / seconds}%` }}>
        {handles.map(([key, label]) => (
          <input key={key} type="range" min="0" max={seconds} step="0.1" value={part[key]} aria-label={label} aria-valuetext={`${part[key].toFixed(1)} seconds`} onChange={move(key)} />
        ))}
      </div>
      <span className="aside">Drag either end to search just a part, 5 seconds or longer.</span>
    </div>
  )
}
