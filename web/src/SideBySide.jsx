import { useEffect, useMemo, useRef, useState } from 'react'
import Controls from './Controls.jsx'
import PairedVideos from './pairedVideos.js'
import TrackedVideo from './TrackedVideo.jsx'
import { clipTitle, loadTracking, videoUrl } from './data.js'
import { litPlayers, matchColour } from './tracking.js'

const LAYERS = { rings: true, trails: true, ball: false }

export function Caption({ name, clip, children }) {
  return (
    <figcaption>
      {name} <span>{clipTitle(clip)}</span>
      {clip.result && <small className="tag">{clip.result}</small>}
      {children}
    </figcaption>
  )
}

function Side({ videoRef, clip, lit, name, onProblem, children }) {
  const [tracking, setTracking] = useState(null)

  useEffect(() => {
    let current = true
    setTracking(null)
    loadTracking(clip.id)
      .then((found) => current && setTracking(found))
      .catch(() => current && onProblem("The tracking for one of these plays couldn't be loaded, so its players aren't lit up."))
    return () => { current = false }
  }, [clip.id, onProblem])

  return (
    <figure>
      <Caption name={name} clip={clip}>{children}</Caption>
      <div className="stage">
        <TrackedVideo videoRef={videoRef} src={videoUrl(clip.id)} tracking={tracking} layers={LAYERS} lit={lit} loop={false} onError={() => onProblem("One of these videos couldn't be loaded. Check that the clips are in your data folder.")} />
      </div>
    </figure>
  )
}

export default function SideBySide({ yours, theirs, match, place }) {
  const yourVideo = useRef(null)
  const theirVideo = useRef(null)
  const [both] = useState(() => ({ current: new PairedVideos([yourVideo, theirVideo]) }))
  const [problem, setProblem] = useState('')
  const [yourLit, theirLit] = useMemo(() => [0, 1].map((side) => litPlayers(match.pairs, side)), [match])

  useEffect(() => both.current.follow(), [both])
  useEffect(() => {
    setProblem('')
    both.current.cue([match.yourStart, match.start], match.length)
  }, [both, match])

  return (
    <>
      <div className="pair">
        <Side videoRef={yourVideo} clip={yours} lit={yourLit} name="Your play" onProblem={setProblem} />
        <Side videoRef={theirVideo} clip={theirs} lit={theirLit} name={`Match ${place}`} onProblem={setProblem}>
          {match.mirrored && <b className="mirrored" title="The same movement on the other side of the court">Mirrored</b>}
        </Side>
      </div>
      <Controls videoRef={both} />
      {problem && <p className="problem" role="alert">{problem}</p>}
      <div className="lit">
        The closest player pairs share a colour in both clips
        {match.pairs.map(([mine, , feet], i) => <span key={mine}><i style={{ '--ring': matchColour(i) }} />{feet.toFixed(1)} ft</span>)}
      </div>
    </>
  )
}
