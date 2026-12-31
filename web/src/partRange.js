export const SHORTEST = 5

const tenth = (value) => Math.round(value * 10) / 10

export function movePart(part, moved, value, seconds) {
  if (moved === 'from') {
    const from = tenth(Math.max(0, Math.min(value, seconds - SHORTEST)))
    return { from, to: Math.min(seconds, Math.max(part.to, tenth(from + SHORTEST))) }
  }
  const to = value >= seconds - 0.05 ? seconds : tenth(Math.max(value, SHORTEST))
  return { from: Math.max(0, Math.min(part.from, tenth(to - SHORTEST))), to }
}
