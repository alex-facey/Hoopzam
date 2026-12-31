import { useState } from 'react'
import { clipTitle, pictureUrl } from './data.js'

export default function Library({ clips, sectionRef }) {
  const [game, setGame] = useState(null)
  const games = [...new Set(clips.map((clip) => clip.game))]
  const shown = clips.filter((clip) => !game || clip.game === game)

  return (
    <section className="wrap" ref={sectionRef}>
      <div className="library-head">
        <h2>Or pick a play from the library</h2>
        <div className="keys">
          {[null, ...games].map((name) => (
            <button key={name ?? 'all'} type="button" className="key" aria-pressed={name === game} onClick={() => setGame(name)}>{name ?? 'All games'}</button>
          ))}
        </div>
      </div>
      <div className="grid">
        {shown.map((clip) => (
          <a key={clip.id} className="card" href={`#/play/${clip.id}`}>
            <div className="shot">
              <img src={pictureUrl(clip.id)} alt="" loading="lazy" width="640" height="360" />
              {clip.seconds && <time>{Math.round(clip.seconds)} s</time>}
            </div>
            <strong>{clipTitle(clip)}</strong>
            {clip.result && <small className="tag">{clip.result}</small>}
          </a>
        ))}
      </div>
    </section>
  )
}
