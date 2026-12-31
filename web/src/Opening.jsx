import { useEffect, useRef, useState } from 'react'
import TrackedVideo from './TrackedVideo.jsx'
import { loadTracking, sendUpload, videoUrl } from './data.js'

const LAYERS = { rings: true, trails: true, ball: false }
const COLOURS = ['#45e6ff', '#ffffff']
const BIGGEST = 500 * 1024 * 1024

export default function Opening({ clipId, active }) {
  const videoRef = useRef(null)
  const [tracking, setTracking] = useState(null)
  const [sending, setSending] = useState(false)
  const [problem, setProblem] = useState('')
  const fileRef = useRef(null)

  useEffect(() => {
    loadTracking(clipId).then(setTracking).catch(() => {})
  }, [clipId])

  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (active && !still) videoRef.current.play().catch(() => {})
    else videoRef.current.pause()
  }, [active])

  const send = async (event) => {
    const file = event.target.files[0]
    event.target.value = ''
    if (!file) return
    if (file.size > BIGGEST) return setProblem('This file is over 500 MB. Trim it to one play and try again.')
    if (!file.size) return setProblem('This file is empty. Pick another one.')
    setProblem('')
    setSending(true)
    try {
      window.location.hash = `#/upload/${await sendUpload(file)}`
    } catch {
      setProblem("The clip couldn't be uploaded. Check that Hoopzam is still running in your terminal, then try again.")
    }
    setSending(false)
  }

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
        <input ref={fileRef} type="file" accept="video/*,.mkv" hidden onChange={send} />
        <button type="button" className="pad" aria-describedby="wait" disabled={sending} onClick={() => fileRef.current.click()}>
          <svg viewBox="0 0 42 42" fill="none" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M21 27V7M12.500 15 21 6.500 29.500 15M6 26v7a3 3 0 0 0 3 3h24a3 3 0 0 0 3-3v-7" />
          </svg>
          <strong>{sending ? 'Copying your clip' : 'Upload a clip'}</strong>
          <span>One NBA play, 5 to 15 seconds, most of the court in view</span>
        </button>
        <div className="soon">
          <p id="wait" role="status" className={problem ? 'problem' : ''}>{problem || 'Tracking a clip takes a few minutes. It stays on this computer.'}</p>
          <a className="key" href="#/library">Browse the library</a>
        </div>
      </div>
    </section>
  )
}
