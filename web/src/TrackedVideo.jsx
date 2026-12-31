import { useEffect, useRef } from 'react'
import { drawTracking } from './tracking.js'

export default function TrackedVideo({ videoRef, src, tracking, layers, cover, colours, lit, children, ...options }) {
  const canvasRef = useRef(null)
  const shownRef = useRef(null)
  const drawRef = useRef(() => {})

  useEffect(() => {
    drawRef.current = () => drawTracking(canvasRef.current, videoRef.current, tracking, shownRef.current, { layers, cover, colours, lit })
    drawRef.current()
  }, [videoRef, tracking, layers, cover, colours, lit])

  useEffect(() => {
    const video = videoRef.current
    shownRef.current = null
    drawRef.current()
    let waiting
    // redraws each time the browser shows a new frame
    // browser reports the exact frame on screen, the normal video clock can be slighly off which would put rings beisde the players
    const onFrame = (_, frame) => {
      shownRef.current = frame.mediaTime
      drawRef.current()
      waiting = video.requestVideoFrameCallback(onFrame)
    }
    waiting = video.requestVideoFrameCallback(onFrame)
    const resized = new ResizeObserver(() => drawRef.current())
    resized.observe(canvasRef.current)
    return () => {
      video.cancelVideoFrameCallback(waiting)
      resized.disconnect()
    }
  }, [videoRef, src])

  return (
    <>
      <video ref={videoRef} src={src} muted loop playsInline preload="auto" {...options} />
      {children}
      <canvas ref={canvasRef} aria-hidden="true" />
    </>
  )
}
