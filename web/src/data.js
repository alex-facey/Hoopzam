// holds every address the page loads from
// if the data eve rmoves only this file changes
const BASE = '/api'

async function readJson(path) {
  const answer = await fetch(`${BASE}/${path}`)
  if (!answer.ok) throw new Error(`${path} gave ${answer.status}`)
  return answer.json()
}

export const loadLibrary = () => readJson('clips.json')
export const loadMatches = (clip, filters) => readJson(`matches/${clip}.json?${new URLSearchParams(filters)}`)
export const loadAccuracy = () => readJson('accuracy.json')
export const loadTracking = (clip) => readJson(`tracking/${clip}.json`)
export const videoUrl = (clip) => `${BASE}/videos/${clip}.mp4`
export const pictureUrl = (clip) => `${BASE}/pictures/${clip}.jpg`
export const clipTitle = (clip) => `${clip.game}, Play ${clip.number}`
