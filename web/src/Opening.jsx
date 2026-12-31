import { useEffect, useRef, useState } from 'react'
import TrackedVideo from './TrackedVideo.jsx'
import { loadTracking, videoUrl } from './data.js'

const LAYERS = { rings: true, trails: true, ball: false }
const COLOURS = ['#45e6ff', '#ffffff']

export default function Opening({ clipId, active }) {
  const videoRef = useRef(null)
  const [tracking, setTracking] = useState(null)
  const [asked, setAsked] = useState(false)

  useEffect(() => {
    loadTracking(clipId).then(setTracking).catch(() => {})
  }, [clipId])

  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (active && !still) videoRef.current.play().catch(() => {})
    else videoRef.current.pause()
  }, [active])

  return (
    <section className="hero">
      <div className="screen">
        <TrackedVideo videoRef={videoRef} src={videoUrl(clipId)} tracking={tracking} layers={LAYERS} colours={COLOURS} preload={active ? 'auto' : 'none'} cover>
          <div className="tint" />
          <div className="shade" />
        </TrackedVideo>
      </div>
      <div className="offer glass">
        <h1>Show Hoopzam a play. It finds others that move the same way.</h1>
        <button type="button" className="pad" aria-describedby="soon" onClick={() => setAsked(true)}>
          <svg viewBox="0 0 42 42" fill="none" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M21 27V7M12.500 15 21 6.500 29.500 15M6 26v7a3 3 0 0 0 3 3h24a3 3 0 0 0 3-3v-7" />
          </svg>
          <strong>Upload a clip</strong>
          <span>One NBA play, 5 to 15 seconds, most of the court in view</span>
        </button>
        <div className={asked ? 'soon nudge' : 'soon'}>
          <p id="soon" role="status">Uploading isn't ready yet. It's the next thing being built. For now, start with a play from the library.</p>
          <a className="key" href="#/library">Browse the library</a>
        </div>
      </div>
    </section>
  )
}
