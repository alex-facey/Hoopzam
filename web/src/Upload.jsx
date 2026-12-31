import { useEffect, useState } from 'react'
import { loadUpload } from './data.js'

const STAGES = [
  ['clean', 'Cleaning up the clip', 'Cropping borders and looking for camera changes'],
  ['court', 'Reading the court', 'Getting the court model ready'],
  ['players', 'Finding the players', 'Getting the player model ready'],
  ['paths', 'Following each player', 'Joining the paths and splitting the teams'],
]
const LOST = "Hoopzam isn't answering. Check that it is still running in your terminal."

export default function Upload({ id, opened, onReady }) {
  const [upload, setUpload] = useState(null)
  const [lost, setLost] = useState('')

  useEffect(() => {
    let current = true
    let waiting
    const look = () => loadUpload(id)
      .then((found) => {
        if (!current) return
        setLost('')
        setUpload(found)
        if (found.state === 'done') {
          onReady({ ...found, id: `upload/${id}`, upload: true })
          if (!opened) window.location.replace(`#/play/upload/${id}`)
        } else if (found.state !== 'failed') waiting = setTimeout(look, 1000)
      })
      .catch((error) => {
        if (!current) return
        if (error.message.endsWith('404')) return setUpload({ state: 'failed', name: 'Upload not found', problem: "This upload doesn't exist. Upload the clip again." })
        setLost(LOST)
        waiting = setTimeout(look, 3000)
      })
    look()
    return () => {
      current = false
      clearTimeout(waiting)
    }
  }, [id, opened, onReady])

  if (!upload) return lost ? <p className="page wrap problem" role="alert">{lost}</p> : null
  const { state, stage, done, total, name, problem } = upload

  if (state === 'failed') {
    return (
      <main className="page wrap">
        <div className="compare-head"><h1>This clip can't be used</h1></div>
        <div className="stage notice refused" role="alert">
          <p>{problem}</p>
          <a className="key" href="#/">Upload another clip</a>
        </div>
      </main>
    )
  }

  const now = state === 'done' ? STAGES.length : STAGES.findIndex(([key]) => key === stage)
  const share = total ? done / total : 0
  const note = state === 'waiting' ? 'Waiting for another clip to finish' : STAGES[now]?.[2]

  return (
    <main className="page wrap watch">
      <div className="stage notice working">
        <svg className="orbit" viewBox="0 0 640 360" aria-hidden="true">
          <ellipse className="floor" cx="320" cy="180" rx="250" ry="112" />
          <ellipse className={total ? 'run' : 'run unknown'} cx="320" cy="180" rx="250" ry="112" pathLength="100" style={total ? { strokeDasharray: 100, strokeDashoffset: 100 - 100 * share } : undefined} />
        </svg>
        <div className="count" role="progressbar" aria-label={STAGES[now]?.[1] ?? 'Waiting'} aria-valuemin="0" aria-valuemax="100" aria-valuenow={total ? Math.round(100 * share) : undefined}>
          {total ? <><strong>{done}</strong><span>of {total} frames</span></> : <span>{note}</span>}
        </div>
      </div>
      <aside className="rack glass">
        <h1>{name}</h1>
        <ol className="steps">
          {STAGES.map(([key, title], i) => <li key={key} data-state={i < now ? 'done' : i === now ? 'now' : 'next'} aria-current={i === now ? 'step' : undefined}>{title}</li>)}
        </ol>
        <p className="aside">This takes a few minutes without a graphics card. Keep Hoopzam running in your terminal.</p>
        {lost && <p className="problem" role="alert">{lost}</p>}
      </aside>
    </main>
  )
}
