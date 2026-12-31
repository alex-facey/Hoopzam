// holds every address the page loads from
// if the data eve rmoves only this file changes
const BASE = '/api'

async function readJson(path) {
  const answer = await fetch(`${BASE}/${path}`)
  if (!answer.ok) throw new Error(`${path} gave ${answer.status}`)
  return answer.json()
}

export const loadLibrary = () => readJson('clips.json')
export const loadMatches = (clip, filters, part) => readJson(`matches/${clip}.json?${new URLSearchParams({ ...filters, ...part })}`)
export const loadUpload = (id) => readJson(`uploads/${id}.json`)
export async function sendUpload(file) {
  const answer = await fetch(`${BASE}/uploads`, { method: 'POST', headers: { 'X-File-Name': encodeURIComponent(file.name) }, body: file })
  if (!answer.ok) throw new Error(`uploading gave ${answer.status}`)
  return (await answer.json()).id
}
export const loadAccuracy = () => readJson('accuracy.json')
export const loadTracking = (clip) => readJson(`tracking/${clip}.json`)
export const videoUrl = (clip) => `${BASE}/videos/${clip}.mp4`
export const pictureUrl = (clip) => `${BASE}/pictures/${clip}.jpg`
export const clipTitle = (clip) => clip.name ?? `${clip.game}, Play ${clip.number}`
