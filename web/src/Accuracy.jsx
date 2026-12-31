import { useEffect, useState } from 'react'
import { loadAccuracy } from './data.js'

const ABOUT = {
  Hoopzam: 'Compares how the players moved',
  SigLIP: 'A basic AI video search that compares how the picture looks',
  Random: 'Plays picked by chance',
}

export default function Accuracy() {
  const [rows, setRows] = useState(null)
  const [problem, setProblem] = useState(false)

  useEffect(() => {
    loadAccuracy().then(setRows).catch(() => setProblem(true))
  }, [])

  const ours = rows?.find((row) => row.method === 'Hoopzam')

  return (
    <main className="page wrap accuracy">
      <h1>How often is a match really the same action?</h1>
      {problem && <p className="problem" role="alert">The accuracy results couldn't be loaded. They come from the judging in Step 9, which has to be finished on this computer.</p>}
      {ours && (
        <>
          <p>{ours.plays} plays were each searched three ways, and every search gave its top {ours.results / ours.plays} results. I judged each result by eye, without being told which method found it.</p>
          <table>
            <thead><tr><th scope="col">Method</th><th scope="col">Results judged the same action</th><th scope="col">Plays with at least one</th></tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.method}>
                  <th scope="row">{row.method}<small>{ABOUT[row.method]}</small></th>
                  <td>
                    <b>{row.yes} of {row.results}</b>
                    <div className="pips" aria-hidden="true">{Array.from({ length: row.results }, (_, i) => <i key={i} className={i < row.yes ? 'yes' : ''} />)}</div>
                  </td>
                  <td><b>{row.hits} of {row.plays}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="small-test">This was a small test: {ours.plays} plays and one judge, so small differences between methods don't mean much.</p>
          <p>{ours.results - ours.yes} of Hoopzam's {ours.results} results were judged a different action, and {ours.plays - ours.hits} of the {ours.plays} plays got no real match at all.</p>
        </>
      )}
    </main>
  )
}
