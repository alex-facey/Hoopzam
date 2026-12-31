import assert from 'node:assert/strict'
import { test } from 'node:test'
import { edgeColour, fitVideo, floorToPixels, litPlayers, pointAt, teamColour, toPixels, trailOf } from './tracking.js'

const still = [10, 0, 0, 0, 10, 0, 0, 0, 1]
const panned = [10, 0, 40, 0, 10, 0, 0, 0, 1]

test('a player between two tracked frames is drawn part of the way', () => {
  assert.deepEqual(pointAt([[0, 100, 200, 40], [4, 108, 220, 44]], 1, 4), [1, 102, 205, 41])
})

test('nobody is drawn before, long after or inside a long gap in a path', () => {
  const points = [[20, 0, 0, 40], [24, 4, 0, 40], [60, 90, 0, 40]]
  assert.equal(pointAt(points, 10, 4), null)
  assert.equal(pointAt(points, 40, 4), null)
  assert.equal(pointAt(points, 64, 4), null)
  assert.equal(pointAt([], 0, 4), null)
})

test('the ball does not slide across a camera cut', () => {
  const ball = [[0, 100, 100, 20, 0], [4, 900, 100, 20, 0]]
  assert.equal(pointAt(ball, 1, 4, 200)[1], 100)
  assert.equal(pointAt(ball, 3, 4, 200)[1], 900)
})

test('missing floor spots stay missing', () => {
  assert.equal(pointAt([[0, 0, 0, 40, null, null], [4, 4, 0, 40, 5, 5]], 2, 4)[4], null)
})

test('perspective is divided out', () => {
  assert.deepEqual(toPixels([10, 0, 0, 0, 10, 0, 0, 0, 2], 4, 6), [20, 30])
})

test('a floor spot moves with the camera', () => {
  const tracking = { step: 4, views: { 0: still, 4: panned } }
  assert.deepEqual(floorToPixels(tracking, 0, 5, 5), [50, 50])
  assert.deepEqual(floorToPixels(tracking, 2, 5, 5), [70, 50])
  assert.equal(floorToPixels(tracking, 8, 5, 5), null)
})

test('a standing player has no trail across the screen when the camera pans', () => {
  const tracking = { fps: 60, step: 4, views: { 8: panned } }
  const person = { points: [[0, 50, 50, 40, 5, 5], [4, 70, 50, 40, 5, 5], [8, 90, 50, 40, 5, 5]] }
  assert.deepEqual(trailOf(person, person.points[2], tracking, 8), [[90, 50], [90, 50], [90, 50]])
})

test('a trail is left out when the court could not be read', () => {
  const person = { points: [[0, 50, 50, 40, 5, 5], [4, 70, 50, 40, null, null]] }
  assert.deepEqual(trailOf(person, person.points[1], { fps: 60, step: 4, views: {} }, 4), [])
})

test('the drawing lines up with black bars and with a cropped video', () => {
  assert.deepEqual(fitVideo({ width: 1280, height: 920 }, { width: 1280, height: 720 }), { scale: 1, left: 0, top: 100 })
  assert.deepEqual(fitVideo({ width: 1280, height: 1440 }, { width: 1280, height: 720 }, true), { scale: 2, left: -640, top: 0 })
})

test('dark teams get a light edge and unknown teams get their own colour', () => {
  const teams = [{ colour: 'black' }, { colour: 'white' }]
  assert.match(edgeColour(teamColour(teams, 1)), /^rgba\(255/)
  assert.match(edgeColour(teamColour(teams, 2)), /^rgba\(2,/)
  assert.equal(teamColour(teams, null), '#ff5fa8')
})

test('a matched pair gets the same colour in both clips', () => {
  const pairs = [[2, 6, 4.2], [6, 1, 4.4]]
  const [yours, theirs] = [litPlayers(pairs, 0), litPlayers(pairs, 1)]
  assert.equal(yours[2], theirs[6])
  assert.equal(yours[6], theirs[1])
  assert.notEqual(yours[2], yours[6])
  assert.equal(yours[9], undefined)
})
