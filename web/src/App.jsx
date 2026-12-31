import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import Accuracy from './Accuracy.jsx'
import Library from './Library.jsx'
import Opening from './Opening.jsx'
import Player from './Player.jsx'
import Results from './Results.jsx'
import Upload from './Upload.jsx'
import { loadLibrary } from './data.js'

const readRoute = () => window.location.hash.slice(2)

export default function App() {
  const [route, setRoute] = useState(readRoute)
  const [library, setLibrary] = useState(null)
  const [problem, setProblem] = useState(false)
  const [uploaded, setUploaded] = useState(null)
  const [layers, setLayers] = useState({ rings: true, trails: true, ball: true })
  const libraryRef = useRef(null)
  const leftAt = useRef(null)
  const [, screen, clipId = null, query = ''] = route.match(/^(play|match)\/([^?]+)\??(.*)$/) ?? []
  const [, uploadId = null] = route.match(/^(?:upload|play\/upload|match\/upload)\/([^?/]+)/) ?? []
  const part = query ? Object.fromEntries(new URLSearchParams(query)) : null
  const atHome = !clipId && !uploadId && route !== 'accuracy'

  useEffect(() => {
    window.history.scrollRestoration = 'manual'
    loadLibrary().then(setLibrary).catch(() => setProblem(true))
    const moved = () => setRoute(readRoute())
    window.addEventListener('hashchange', moved)
    return () => window.removeEventListener('hashchange', moved)
  }, [])

  useLayoutEffect(() => {
    if (!library) return
    if (route === 'library' && leftAt.current !== null) window.scrollTo(0, leftAt.current)
    else if (route === 'library') libraryRef.current.scrollIntoView()
    else window.scrollTo(0, 0)
    if (!clipId) leftAt.current = null
  }, [route, clipId, library])

  const openCard = (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || !event.target.closest('.card')) return
    leftAt.current = window.scrollY
    window.history.replaceState(null, '', '#/library')
  }

  const ready = uploaded?.id === `upload/${uploadId}`
  const clip = clipId && (uploadId ? ready && uploaded : library?.clips.find((one) => one.id === clipId))

  return (
    <>
      <header className="top">
        <a className="brand" href="#/">
          <svg viewBox="0 0 34 34" fill="none" strokeWidth="3" strokeLinecap="round" aria-hidden="true">
            <ellipse cx="17" cy="24" rx="14" ry="6" stroke="#1c6bff" />
            <path d="M4 5c7-2 12 2 12 9 0 4 1 7 1 10" stroke="#45e6ff" />
          </svg>
          Hoopzam
        </a>
        <nav><a href="#/">Upload</a><a href="#/library">Library</a><a href="#/accuracy">Accuracy</a></nav>
      </header>
      {problem && <p className="page wrap problem" role="alert">The plays couldn't be loaded. Check that Hoopzam is still running in your terminal, then reload this page.</p>}
      {library && (
        <main hidden={!atHome} onClickCapture={openCard}>
          {library.opening && <Opening clipId={library.opening} active={atHome} />}
          <Library clips={library.clips} sectionRef={libraryRef} />
        </main>
      )}
      {route === 'accuracy' && <Accuracy />}
      {uploadId && !(clipId && ready) && <Upload key={uploadId} id={uploadId} onReady={setUploaded} opened={Boolean(clipId)} />}
      {library && clip && screen === 'match' && <Results key={route} clip={clip} library={library} part={part} />}
      {clip && screen === 'play' && <Player key={clip.id} clip={clip} part={part} layers={layers} onLayers={setLayers} />}
      {library && clipId && !uploadId && !clip && <p className="page wrap problem">This play isn't in the library. <a href="#/library">Pick another one</a>.</p>}
    </>
  )
}
