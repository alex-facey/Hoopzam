// makes two videos act like one 
// the play bar from step 10 only knows how to controlone video this lets same bar control both clips
const SLIP_ALLOWED = 0.02
const SLIP_TOO_BIG = 0.25

export default class PairedVideos extends EventTarget {
  constructor(refs) {
    super()
    this.refs = refs
    this.starts = refs.map(() => 0)
    this.duration = 0
    this.paused = true
    this.target = null
    this.landing = false
  }

  get videos() {
    return this.refs.map((ref) => ref.current)
  }

  get seeking() {
    return this.target !== null || this.landing
  }

  get currentTime() {
    if (this.target !== null) return this.target
    const [first] = this.videos
    return first ? this.within(first.currentTime - this.starts[0]) : 0
  }

  set currentTime(seconds) {
    this.target = this.within(seconds)
    this.step()
  }

  within(seconds) {
    return Math.max(0, Math.min(this.duration, seconds))
  }

  cue(starts, duration) {
    this.starts = starts
    this.duration = duration
    this.paused = false
    this.videos.forEach((video) => video.pause())
    this.currentTime = 0
  }

  async play() {
    this.paused = false
    this.step()
  }

  pause() {
    this.paused = true
    this.videos.forEach((video) => video.pause())
    if (!this.seeking) this.currentTime = this.currentTime
  }

  step() {
    const videos = this.videos
    if (videos.some((video) => !video || video.readyState < 1)) return
    if (this.target !== null) {
      const seconds = this.target
      this.target = null
      this.landing = true
      videos.forEach((video, i) => {
        video.pause()
        video.playbackRate = 1
        video.currentTime = this.starts[i] + seconds
      })
      return
    }
    if (this.landing) {
      if (videos.some((video) => video.seeking || video.readyState < 2)) return
      this.landing = false
      this.dispatchEvent(new Event('seeked'))
      if (this.seeking) return
    }
    if (!this.paused) videos.filter((video) => video.paused).forEach((video) => this.start(video))
  }

  start(video) {
    video.play().catch((error) => {
      if (error.name === 'NotAllowedError') this.pause()
    })
  }

  // checks how far the second clip has slipped from the first and corrects it
  // two videos never play at exactly same speed, a small slip is fixed with a 5% speed change you barely notice and only a big slip needs a visible jump
  keepTogether() {
    if (this.paused || this.seeking) return
    const [first, second] = this.videos
    const now = first.currentTime - this.starts[0]
    const slip = second.currentTime - this.starts[1] - now
    if (now >= this.duration - SLIP_ALLOWED || first.ended || second.ended) this.currentTime = 0
    else if (Math.abs(slip) > SLIP_TOO_BIG) this.currentTime = now
    else {
      const rate = Math.abs(slip) < SLIP_ALLOWED ? 1 : slip > 0 ? 0.95 : 1.05
      if (second.playbackRate !== rate) second.playbackRate = rate
      if (first.paused || second.paused) this.step()
    }
  }

  follow() {
    const step = () => this.step()
    const videos = this.videos
    const events = ['loadedmetadata', 'loadeddata', 'canplay', 'seeked']
    videos.forEach((video) => events.forEach((name) => video.addEventListener(name, step)))
    let waiting
    const look = () => {
      this.keepTogether()
      waiting = requestAnimationFrame(look)
    }
    look()
    return () => {
      cancelAnimationFrame(waiting)
      videos.forEach((video) => events.forEach((name) => video.removeEventListener(name, step)))
    }
  }
}
