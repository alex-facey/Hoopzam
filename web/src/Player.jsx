import { useEffect, useRef, useState } from 'react'
import Controls from './Controls.jsx'
import TrackedVideo from './TrackedVideo.jsx'
import { clipTitle, loadTracking, videoUrl } from './data.js'
import { teamColour } from './tracking.js'

const LAYERS = [['rings', 'Rings'], ['trails', 'Trails'], ['ball', 'Ball']]

export default function Player({ clip, layers, onLayers }) {
  const videoRef = useRef(null)
  const viewerRef = useRef(null)
  const [tracking, setTracking] = useState(null)
  const [problem, setProblem] = useState('')

  useEffect(() => {
    let current = true
    setTracking(null)
    setProblem('')
    loadTracking(clip.id)
      .then((found) => current && setTracking(found))
      .catch(() => current && setProblem("The tracking for this play couldn't be loaded, so only the video is shown."))
    return () => { current = false }
  }, [clip.id])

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
        <a className="main-action" href={`#/match/${clip.id}`}>Find more like this</a>
        {problem && <p className="problem" role="alert">{problem}</p>}
      </aside>
    </main>
  )
}
