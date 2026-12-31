const TRAIL_SECONDS = 1.2
const TRAIL_BREAK = 70
const BALL_JUMP = 200
const CAMERA_JUMP = 120
const BALL = '#ff8c1a'
const NO_TEAM = '#ff5fa8'
const DARK_EDGE = 'rgba(2, 6, 18, 0.9)'
const LIGHT_EDGE = 'rgba(255, 255, 255, 0.95)'
const MATCH_COLOURS = ['#45e6ff', '#ffd23f', '#ff5fa8', '#7dff6b', '#ff8a3d']
const TEAM_COLOURS = {
  white: '#ffffff', black: '#16181d', gray: '#b4bcc8', red: '#eb3232',
  maroon: '#a32a4c', orange: '#ff7d1e', yellow: '#ffd728', green: '#2fd06a',
  teal: '#1eb4be', 'light blue': '#6ec8ff', blue: '#2f7bff', navy: '#1c3f8f',
  purple: '#a45bff', pink: '#ff78be',
}

export function teamColour(teams, number) {
  return TEAM_COLOURS[teams[number - 1]?.colour] ?? NO_TEAM
}

export function matchColour(place) {
  return MATCH_COLOURS[place % MATCH_COLOURS.length]
}

export function litPlayers(pairs, side) {
  return Object.fromEntries(pairs.map((pair, place) => [pair[side], matchColour(place)]))
}

export function edgeColour(colour) {
  const [red, green, blue] = [1, 3, 5].map((i) => parseInt(colour.slice(i, i + 2), 16))
  return red * 0.3 + green * 0.59 + blue * 0.11 > 95 ? DARK_EDGE : LIGHT_EDGE
}

// finds where a player or the ball is at one frame, including frames between tracked ones
// only every 4th frame was tracked, so rings would jump without filling in
export function pointAt(points, frame, step, maxJump = Infinity) {
  const last = points.length - 1
  if (last < 0 || frame <= points[0][0] - step || frame >= points[last][0] + step) return null
  if (frame <= points[0][0]) return points[0]
  if (frame >= points[last][0]) return points[last]
  let low = 0
  let high = last
  while (high - low > 1) {
    const middle = (low + high) >> 1
    if (points[middle][0] <= frame) low = middle
    else high = middle
  }
  const [before, after] = [points[low], points[high]]
  const share = (frame - before[0]) / (after[0] - before[0])
  const nearest = share < 0.5 ? before : after
  if (after[0] - before[0] > step * 3) return Math.abs(nearest[0] - frame) < step ? nearest : null
  if (Math.hypot(after[1] - before[1], after[2] - before[2]) > maxJump) return nearest
  return before.map((value, i) => (value === null || after[i] === null ? null : value + (after[i] - value) * share))
}

export function toPixels(view, x, y) {
  const depth = view[6] * x + view[7] * y + view[8]
  return [(view[0] * x + view[1] * y + view[2]) / depth, (view[3] * x + view[4] * y + view[5]) / depth]
}

// turns a spot on the court into a pixel for the frame on screen
// the camera moves, so an old screen position no longer points at the same bit of floor
export function floorToPixels(tracking, frame, x, y) {
  const before = Math.floor(frame / tracking.step) * tracking.step
  const view = tracking.views[before]
  if (!view) return null
  const spot = toPixels(view, x, y)
  const next = tracking.views[before + tracking.step]
  if (!next) return spot
  const later = toPixels(next, x, y)
  if (Math.hypot(later[0] - spot[0], later[1] - spot[1]) > CAMERA_JUMP) return spot
  const share = (frame - before) / tracking.step
  return [spot[0] + (later[0] - spot[0]) * share, spot[1] + (later[1] - spot[1]) * share]
}

export function trailOf(person, now, tracking, frame) {
  const oldest = frame - TRAIL_SECONDS * tracking.fps
  const seen = person.points.filter((point) => point[0] > oldest && point[0] < frame && point[4] !== null)
  const spots = seen.map((_, i) => {
    const near = seen.slice(Math.max(0, i - 3), i + 4)
    const x = near.reduce((total, point) => total + point[4], 0) / near.length
    const y = near.reduce((total, point) => total + point[5], 0) / near.length
    return floorToPixels(tracking, frame, x, y)
  })
  return spots.includes(null) ? [] : [...spots, [now[1], now[2]]]
}

export function fitVideo(box, video, cover = false) {
  const scale = (cover ? Math.max : Math.min)(box.width / video.width, box.height / video.height)
  return { scale, left: (box.width - video.width * scale) / 2, top: (box.height - video.height * scale) / 2 }
}

function twice(pen, colour, width, trace) {
  for (const [ink, size] of [[edgeColour(colour), width + 3.4], [colour, width]]) {
    pen.strokeStyle = ink
    pen.lineWidth = size
    pen.beginPath()
    trace()
    pen.stroke()
  }
}

function drawTrail(pen, trail, colour) {
  const edge = edgeColour(colour)
  for (const [ink, extra, strength] of [[edge, 3, 0.55], [colour, 0, 1]]) {
    for (let i = 1; i < trail.length; i++) {
      const [from, to] = [trail[i - 1], trail[i]]
      if (Math.hypot(to[0] - from[0], to[1] - from[1]) > TRAIL_BREAK) continue
      const newness = i / trail.length
      pen.globalAlpha = Math.min(1, newness * 1.6) * strength
      pen.strokeStyle = ink
      pen.lineWidth = 1.5 + 4 * newness + extra
      pen.beginPath()
      pen.moveTo(...from)
      pen.lineTo(...to)
      pen.stroke()
    }
  }
  pen.globalAlpha = 1
}

function drawRing(pen, now, colour) {
  const radius = Math.max(15, now[3] * 0.48)
  twice(pen, colour, 3.6, () => pen.ellipse(now[1], now[2], radius, radius * 0.36, 0, 0, Math.PI * 2))
}

function drawBall(pen, ball) {
  pen.setLineDash(ball[4] > 0.5 ? [5, 7] : [])
  twice(pen, BALL, 3.6, () => pen.arc(ball[1], ball[2], Math.max(11, ball[3] * 0.72), 0, Math.PI * 2))
  pen.setLineDash([])
}

// wipes the canvas, matches it to the videos size, then draws trails, rings and the ball
// the video can be any size on screen, usong the same scale for both keeps the drawing on the players
export function drawTracking(canvas, video, tracking, seconds, { layers, cover = false, colours, lit }) {
  const sharpness = window.devicePixelRatio || 1
  const width = Math.round(canvas.clientWidth * sharpness)
  const height = Math.round(canvas.clientHeight * sharpness)
  if (canvas.width !== width || canvas.height !== height) Object.assign(canvas, { width, height })
  const pen = canvas.getContext('2d')
  pen.setTransform(1, 0, 0, 1, 0, 0)
  pen.clearRect(0, 0, width, height)
  if (!tracking || !video.videoWidth || seconds === null) return

  const { scale, left, top } = fitVideo({ width, height }, { width: video.videoWidth, height: video.videoHeight }, cover)
  pen.setTransform(scale, 0, 0, scale, left, top)
  const frame = Math.round(seconds * tracking.fps)
  const people = tracking.people
    .filter((person) => !lit || lit[person.id])
    .map((person) => ({
      person,
      now: pointAt(person.points, frame, tracking.step),
      colour: lit?.[person.id] ?? colours?.[person.team - 1] ?? teamColour(tracking.teams, person.team),
    }))
    .filter(({ now }) => now)
    .sort((a, b) => a.now[2] - b.now[2])

  if (layers.trails) people.forEach(({ person, now, colour }) => drawTrail(pen, trailOf(person, now, tracking, frame), colour))
  if (layers.rings) people.forEach(({ now, colour }) => drawRing(pen, now, colour))
  const ball = layers.ball && pointAt(tracking.ball, frame, tracking.step, BALL_JUMP)
  if (ball) drawBall(pen, ball)
}
