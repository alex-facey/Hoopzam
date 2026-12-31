// the results page, runs the search , shows the best matches beside your cup and ksuts the five closest plays with filters
// this the main fetayure, it also epxlains what happened when a clip cant be searched or no play fits the filters, so you can never get a blank page 
import { useEffect, useState } from 'react'
import SideBySide, { Caption } from './SideBySide.jsx'
import { clipTitle, loadMatches, pictureUrl } from './data.js'

const NO_FILTERS = { action: '', result: '', team: '' }
const RESULTS = [{ value: 'made', name: 'Made' }, { value: 'missed', name: 'Missed' }]

function Choice({ label, value, any, options, disabled, onChange }) {
  return (
    <select className={value ? 'key set' : 'key'} aria-label={label} value={value} disabled={disabled} onChange={(event) => onChange(event.target.value)}>
      <option value="">{any}</option>
      {options.map((option) => <option key={option.value} value={option.value}>{option.name}</option>)}
    </select>
  )
}

export default function Results({ clip, library, part }) {
  const [filters, setFilters] = useState(NO_FILTERS)
  const [found, setFound] = useState(null)
  const [problem, setProblem] = useState(false)
  const [place, setPlace] = useState(0)
  const partQuery = part ? `?${new URLSearchParams(part)}` : ''

  useEffect(() => {
    let current = true
    setProblem(false)
    loadMatches(clip.id, filters, part && Object.fromEntries(new URLSearchParams(partQuery)))
      .then((answer) => {
        if (!current) return
        setPlace(0)
        setFound(answer)
      })
      .catch(() => current && setProblem(true))
    return () => { current = false }
  }, [clip.id, filters, partQuery])

  const { actions, teams } = library.filters
  const notAShot = actions.some((action) => action.value === filters.action && !action.shot)
  const choose = (change) => {
    const next = { ...filters, ...change }
    const isShot = !next.action || actions.find((action) => action.value === next.action).shot
    setFilters(isShot ? next : { ...next, result: '' })
  }
  const show = (i) => {
    setPlace(i)
    window.scrollTo(0, 0)
  }
  const clipOf = (match) => library.clips.find((one) => one.id === match.clip)
  const match = !problem && found?.matches[place]
  const searching = !found && !problem
  const unreadable = found && !found.readable

  let title = 'No other play fits these filters'
  if (problem) title = "The search didn't finish"
  else if (searching) title = 'Finding plays that move the same way'
  else if (unreadable) title = part ? "This part can't be searched" : "This play can't be searched"
  else if (match) title = `Match ${place + 1}: players ${match.score.toFixed(1)} ft apart on average`

  return (
    <main className="page wrap">
      <div className="compare-head">
        <h1>{title}</h1>
        <a className="key" href={`#/play/${clip.id}${partQuery}`}>Back to your play</a>
      </div>
      {match ? <SideBySide yours={clip} theirs={clipOf(match)} match={match} place={place + 1} /> : (
        <div className="pair">
          <figure>
            <Caption name="Your play" clip={clip} />
            <div className="stage"><img src={pictureUrl(clip.id)} alt="" /></div>
          </figure>
          <figure>
            <figcaption>Closest play</figcaption>
            <div className="stage notice" role="status">
              {searching && <><div className="pulse" aria-hidden="true"><i /><i /></div><p>Searching {library.searchable} plays. This takes a few seconds.</p></>}
              {problem && <><p>Check that Hoopzam is still running in your terminal, then try again.</p><button type="button" className="key" onClick={() => setFilters({ ...filters })}>Try again</button></>}
              {!problem && unreadable && <><p>Hoopzam couldn't follow enough players for 5 seconds in this {part ? 'part' : 'clip'}, so there is nothing to compare.</p>{part ? <a className="key" href={`#/match/${clip.id}`}>Search the whole clip</a> : <a className="key" href="#/library">Pick another play</a>}</>}
              {!problem && found?.readable && <><p>The whole library was checked. Loosen a filter or clear them all.</p><button type="button" className="key" onClick={() => setFilters(NO_FILTERS)}>Clear filters</button></>}
            </div>
          </figure>
        </div>
      )}
      {!unreadable && (
        <div className="more">
          <h2>Closest plays</h2>
          <div className="keys">
            <Choice label="Action" any="Any action" value={filters.action} options={actions} onChange={(action) => choose({ action })} />
            <Choice label="Made or missed" any="Made or missed" value={filters.result} options={RESULTS} disabled={notAShot} onChange={(result) => choose({ result })} />
            <Choice label="Team" any="Any team" value={filters.team} options={teams.map((team) => ({ value: team, name: team }))} onChange={(team) => choose({ team })} />
          </div>
        </div>
      )}
      {match && (
        <div className="ranks">
          {found.matches.map((one, i) => {
            const other = clipOf(one)
            return (
              <button key={one.clip} type="button" className="card" aria-pressed={i === place} onClick={() => show(i)}>
                <div className="shot">
                  <img src={pictureUrl(one.clip)} alt="" width="640" height="360" />
                  <time>{one.score.toFixed(1)} ft</time>
                </div>
                <strong>{clipTitle(other)}</strong>
                {other.result && <small className="tag">{other.result}</small>}
                {one.mirrored && <small className="tag flip">Mirrored</small>}
              </button>
            )
          })}
        </div>
      )}
    </main>
  )
}
