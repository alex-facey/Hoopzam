import { useEffect, useRef, useState } from 'react'
import Controls from './Controls.jsx'
import PartPicker, { SHORTEST } from './PartPicker.jsx'
import TrackedVideo from './TrackedVideo.jsx'
import { clipTitle, loadTracking, videoUrl } from './data.js'
import { teamColour } from './tracking.js'

const LAYERS = [['rings', 'Rings'], ['trails', 'Trails'], ['ball', 'Ball']]

function cleanedUp({ length, start, end, cropped }) {
  const cut = length - (end - start) > 0.3
  if (!cut && !cropped) return ''
  const borders = cropped ? 'Black borders were cropped.' : ''
  return cut ? `Using ${start.toFixed(1)} to ${end.toFixed(1)} s of your ${length.toFixed(1)} s recording, the longest part without a pause or a camera change. ${borders}` : borders
}

export default function Player({ clip, part, layers, onLayers }) {
  const videoRef = useRef(null)
  const viewerRef = useRef(null)
  const [tracking, setTracking] = useState(null)
  const [problem, setProblem] = useState('')
  const whole = { from: 0, to: clip.seconds }
  const [chosen, setChosen] = useState(part ? { from: Number(part.from), to: Number(part.to) } : whole)
  const narrowed = chosen.from > 0 || chosen.to < clip.seconds

  useEffect(() => {
    let current = true
    setTracking(null)
    setProblem('')
    loadTracking(clip.id)
      .then((found) => current && setTracking(found))
      .catch(() => current && setProblem("The tracking for this play couldn't be loaded, so only the video is shown."))
    return () => { current = false }
  }, [clip.id])

  const choose = (next, moved) => {
    setChosen(next)
    videoRef.current.pause()
    videoRef.current.currentTime = Math.max(0, next[moved] - (moved === 'to' ? 0.05 : 0))
  }
  const unclear = tracking?.people.some((person) => !person.team)

  return (
    <main className="page wrap watch">
      <div className="viewer" ref={viewerRef}>
        <div className="stage">
          <TrackedVideo videoRef={videoRef} src={videoUrl(clip.id)} tracking={tracking} layers={layers} autoPlay onError={() => setProblem("This video couldn't be loaded. Check that the clips are in your data folder.")} />
        </div>
        <Controls videoRef={videoRef} viewerRef={viewerRef} />
      </div>
      <aside className="rack glass">
        <div>
          <h1>{clipTitle(clip)}</h1>
          {clip.result && <small className="tag">{clip.result}</small>}
          {clip.upload && <p className="aside">{cleanedUp(clip)}</p>}
        </div>
        <div className="switches">
          {LAYERS.map(([key, name]) => (
            <button key={key} type="button" className="switch" aria-pressed={layers[key]} onClick={() => onLayers({ ...layers, [key]: !layers[key] })}>
              {name}<i />
            </button>
          ))}
        </div>
        {tracking && (
          <div className="sides">
            {tracking.teams.map((team, i) => (
              <span key={team.colour}><i style={{ '--ring': teamColour(tracking.teams, i + 1) }} />{team.name ?? team.colour}</span>
            ))}
            {unclear && <span><i style={{ '--ring': teamColour([], 0) }} />Team unclear</span>}
          </div>
        )}
        {clip.upload && clip.searchable && clip.seconds > SHORTEST + 0.2 && <PartPicker seconds={clip.seconds} part={chosen} onChange={choose} onWhole={narrowed ? () => setChosen(whole) : null} />}
        {clip.searchable === false
          ? <p className="problem">This clip can't be searched. Hoopzam couldn't follow enough players for 5 seconds in a row.</p>
          : <a className="main-action" href={`#/match/${clip.id}${clip.upload && narrowed ? `?${new URLSearchParams(chosen)}` : ''}`}>Find more like this</a>}
        {problem && <p className="problem" role="alert">{problem}</p>}
      </aside>
    </main>
  )
}
