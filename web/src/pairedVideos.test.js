import assert from 'node:assert/strict'
import { test } from 'node:test'
import PairedVideos from './pairedVideos.js'

function fakeVideo() {
  return {
    readyState: 4, paused: true, seeking: false, ended: false, playbackRate: 1, time: 0,
    get currentTime() { return this.time },
    set currentTime(seconds) { this.time = seconds; this.seeking = true },
    play() { this.paused = false; return Promise.resolve() },
    pause() { this.paused = true },
  }
}

function makePair() {
  const videos = [fakeVideo(), fakeVideo()]
  const pair = new PairedVideos(videos.map((current) => ({ current })))
  const land = (video) => { video.seeking = false; pair.step() }
  return { pair, videos, land }
}

function playing() {
  const made = makePair()
  made.pair.cue([1, 3], 5)
  made.videos.forEach(made.land)
  return made
}

test('both clips jump to their own matching second and wait for each other', () => {
  const { pair, videos, land } = makePair()
  pair.cue([1, 3], 5)
  assert.deepEqual(videos.map((video) => video.time), [1, 3])
  land(videos[0])
  assert.ok(videos[0].paused)
  land(videos[1])
  assert.ok(videos.every((video) => !video.paused))
})

test('nothing starts until both videos have loaded', () => {
  const { pair, videos } = makePair()
  videos[1].readyState = 0
  pair.cue([1, 3], 5)
  assert.equal(videos[0].time, 0)
  videos[1].readyState = 4
  pair.step()
  assert.deepEqual(videos.map((video) => video.time), [1, 3])
})

test('dragging moves both clips and stays inside the matching part', () => {
  const { pair, videos, land } = playing()
  pair.currentTime = 2
  assert.deepEqual(videos.map((video) => video.time), [3, 5])
  videos.forEach(land)
  pair.currentTime = 99
  assert.deepEqual(videos.map((video) => video.time), [6, 8])
})

test('pausing stops both on the same moment', () => {
  const { pair, videos, land } = playing()
  videos[0].time = 2
  videos[1].time = 4.05
  pair.pause()
  videos.forEach(land)
  assert.ok(videos.every((video) => video.paused))
  assert.deepEqual(videos.map((video) => video.time), [2, 4])
})

test('skipping while paused stays paused', () => {
  const { pair, videos, land } = playing()
  pair.pause()
  videos.forEach(land)
  pair.currentTime = 3
  videos.forEach(land)
  assert.ok(videos.every((video) => video.paused))
})

test('a clip that slips a little is nudged and one that slips a lot jumps back', () => {
  const { pair, videos } = playing()
  videos[0].time = 2
  videos[1].time = 4.05
  pair.keepTogether()
  assert.equal(videos[1].playbackRate, 0.95)
  videos[1].time = 4
  pair.keepTogether()
  assert.equal(videos[1].playbackRate, 1)
  videos[1].time = 4.5
  pair.keepTogether()
  assert.deepEqual(videos.map((video) => video.time), [2, 4])
})

test('both clips start again together at the end', () => {
  const { pair, videos, land } = playing()
  videos[0].time = 6
  videos[1].time = 7.9
  pair.keepTogether()
  assert.deepEqual(videos.map((video) => video.time), [1, 3])
  videos.forEach(land)
  assert.ok(videos.every((video) => !video.paused))
})
