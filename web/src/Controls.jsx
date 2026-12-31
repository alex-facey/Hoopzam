import { useEffect, useRef, useState } from 'react'

const ICONS = {
  play: <path d="M6 3.500v17l14-8.500z" fill="currentColor" />,
  pause: <path d="M5 3h5v18H5zM14 3h5v18h-5z" fill="currentColor" />,
  back: <path d="M11 4 3 12l8 8M21 4l-8 8 8 8" fill="none" stroke="currentColor" strokeWidth="3" />,
  forward: <path d="m13 4 8 8-8 8M3 4l8 8-8 8" fill="none" stroke="currentColor" strokeWidth="3" />,
  full: <path d="M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6" fill="none" stroke="currentColor" strokeWidth="3" />,
}

function RoundButton({ icon, label, className = '', onClick }) {
  return (
    <button type="button" className={`round ${className}`} aria-label={label} title={label} onClick={onClick}>
      <svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[icon]}</svg>
    </button>
  )
}

export default function Controls({ videoRef, viewerRef }) {
  const [state, setState] = useState({ now: 0, length: 0, playing: false })
  const wanted = useRef(null)

  useEffect(() => {
    let waiting
    const look = () => {
      const video = videoRef.current
      const next = { now: video.currentTime, length: video.duration || 0, playing: !video.paused }
      setState((old) => (Object.keys(next).every((key) => old[key] === next[key]) ? old : next))
      waiting = requestAnimationFrame(look)
    }
    look()
    return () => cancelAnimationFrame(waiting)
  }, [videoRef])

  useEffect(() => {
    const video = videoRef.current
    // while the video is still jumping, remmebers only the newest place you dragged tp
    // dragging asks for dozens of jumps a second which would make the video lag
    const seekAgain = () => {
      const time = wanted.current
      wanted.current = null
      if (time !== null) video.currentTime = time
    }
    video.addEventListener('seeked', seekAgain)
    return () => video.removeEventListener('seeked', seekAgain)
  }, [videoRef])

  const seek = (seconds) => {
    const video = videoRef.current
    const time = Math.max(0, Math.min(state.length - 0.05, seconds))
    if (video.seeking) wanted.current = time
    else video.currentTime = time
  }
  const toggle = () => {
    const video = videoRef.current
    if (video.paused) video.play().catch(() => {})
    else video.pause()
  }
  const fullScreen = () => (document.fullscreenElement ? document.exitFullscreen() : viewerRef.current.requestFullscreen())
  const { now, length, playing } = state

  return (
    <div className="deck glass">
      <RoundButton icon={playing ? 'pause' : 'play'} label={playing ? 'Pause' : 'Play'} className="play" onClick={toggle} />
      <RoundButton icon="back" label="Back 1 second" onClick={() => seek(now - 1)} />
      <RoundButton icon="forward" label="Forward 1 second" onClick={() => seek(now + 1)} />
      <div className="scrub" style={{ '--at': `${length ? (100 * now) / length : 0}%`, '--ticks': Math.max(1, Math.round(length)) }}>
        <input type="range" min="0" max={length || 1} step="0.01" value={now} aria-label="Position in the clip" aria-valuetext={`${now.toFixed(1)} seconds`} onChange={(event) => seek(Number(event.target.value))} />
        <div className="ticks" />
      </div>
      <div className="clock">{now.toFixed(1)} <span>/ {length.toFixed(1)} s</span></div>
      {viewerRef && <RoundButton icon="full" label="Full screen" onClick={fullScreen} />}
    </div>
  )
}
