// Game sounds, synthesised with the Web Audio API (no audio files).
// Browsers only allow audio after the player clicks or presses a key, so the
// audio context is created lazily and unlocked on the first interaction.

export type SoundName =
  | 'click' | 'send' | 'yes' | 'no' | 'maybe' | 'wrong' | 'hint' | 'win' | 'lose'
  | 'step' | 'stone' | 'scroll' | 'caught' | 'tick' | 'torch' | 'vault' | 'punch' | 'key' | 'alert'

let ctx: AudioContext | null = null
let master: GainNode | null = null
let sfx: GainNode | null = null
let ambienceBus: GainNode | null = null
let ambienceNodes: AudioScheduledSourceNode[] = []
let noiseBuffer: AudioBuffer | null = null
let lastStep = 0
let volume = 0.8 // 0..1, set from the menu slider

/** Slider position -> gain. Squared so the slider feels even to the ear. */
const masterLevel = () => 1.4 * volume * volume

function audio() {
  if (ctx) return ctx
  const AC = window.AudioContext || (window as any).webkitAudioContext
  if (!AC) return null
  ctx = new AC()
  // a limiter at the end keeps the louder mix from distorting when sounds overlap
  const limiter = ctx.createDynamicsCompressor()
  limiter.threshold.value = -6
  limiter.knee.value = 6
  limiter.ratio.value = 12
  limiter.attack.value = 0.003
  limiter.release.value = 0.15
  limiter.connect(ctx.destination)
  master = ctx.createGain()
  master.gain.value = masterLevel()
  master.connect(limiter)
  sfx = ctx.createGain()
  sfx.gain.value = 2.2 // effects bus: about 4x louder than before
  sfx.connect(master)
  ambienceBus = ctx.createGain()
  ambienceBus.gain.value = 0
  ambienceBus.connect(master)
  // one second of white noise, reused for footsteps, rustles and whooshes
  noiseBuffer = ctx.createBuffer(1, ctx.sampleRate, ctx.sampleRate)
  const data = noiseBuffer.getChannelData(0)
  for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
  return ctx
}

/** A single note with a soft attack and exponential fade. */
function tone(freq: number, dur: number, opts: { type?: OscillatorType; vol?: number; delay?: number; slide?: number } = {}) {
  const c = audio()
  if (!c || !sfx) return
  const t = c.currentTime + (opts.delay ?? 0)
  const osc = c.createOscillator()
  const g = c.createGain()
  osc.type = opts.type ?? 'sine'
  osc.frequency.setValueAtTime(freq, t)
  if (opts.slide) osc.frequency.exponentialRampToValueAtTime(opts.slide, t + dur)
  g.gain.setValueAtTime(0.0001, t)
  g.gain.exponentialRampToValueAtTime(opts.vol ?? 0.3, t + 0.012)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  osc.connect(g).connect(sfx)
  osc.start(t)
  osc.stop(t + dur + 0.05)
}

/** Filtered noise burst: footsteps, paper, wind. */
function noise(dur: number, opts: { freq?: number; q?: number; vol?: number; delay?: number; type?: BiquadFilterType; sweep?: number } = {}) {
  const c = audio()
  if (!c || !sfx || !noiseBuffer) return
  const t = c.currentTime + (opts.delay ?? 0)
  const src = c.createBufferSource()
  src.buffer = noiseBuffer
  const f = c.createBiquadFilter()
  f.type = opts.type ?? 'bandpass'
  f.frequency.setValueAtTime(opts.freq ?? 1200, t)
  if (opts.sweep) f.frequency.exponentialRampToValueAtTime(opts.sweep, t + dur)
  f.Q.value = opts.q ?? 1
  const g = c.createGain()
  g.gain.setValueAtTime(0.0001, t)
  g.gain.exponentialRampToValueAtTime(opts.vol ?? 0.3, t + 0.01)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  src.connect(f).connect(g).connect(sfx)
  src.start(t, Math.random() * 0.5)
  src.stop(t + dur + 0.05)
}

const SOUNDS: Record<SoundName, () => void> = {
  click: () => tone(880, 0.06, { type: 'triangle', vol: 0.12 }),
  send: () => { tone(660, 0.08, { type: 'triangle', vol: 0.14 }); tone(990, 0.1, { type: 'triangle', vol: 0.1, delay: 0.05 }) },
  yes: () => { tone(523, 0.18, { vol: 0.22 }); tone(784, 0.3, { vol: 0.2, delay: 0.09 }) },
  no: () => { tone(392, 0.18, { vol: 0.22 }); tone(262, 0.34, { vol: 0.22, delay: 0.09 }) },
  maybe: () => { tone(440, 0.4, { type: 'triangle', vol: 0.16, slide: 470 }); tone(466, 0.4, { type: 'triangle', vol: 0.1, delay: 0.05, slide: 440 }) },
  wrong: () => { tone(140, 0.35, { type: 'sawtooth', vol: 0.16, slide: 70 }); noise(0.25, { freq: 200, type: 'lowpass', vol: 0.3 }) },
  hint: () => [988, 1319, 1568].forEach((f, i) => tone(f, 0.5, { vol: 0.12, delay: i * 0.07 })),
  win: () => {
    [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.45, { type: 'triangle', vol: 0.2, delay: i * 0.11 }))
    ;[1047, 1319, 1568].forEach(f => tone(f, 1.2, { vol: 0.1, delay: 0.5 }))
  },
  lose: () => [392, 330, 262, 196].forEach((f, i) => tone(f, 0.5, { vol: 0.18, delay: i * 0.18 })),
  step: () => {
    const now = performance.now()
    if (now - lastStep < 70) return // fast swipes/keys shouldn't turn into a buzz
    lastStep = now
    noise(0.07, { freq: 300 + Math.random() * 120, q: 2, vol: 0.18, type: 'bandpass' })
  },
  stone: () => { tone(1760, 0.9, { vol: 0.09 }); tone(2637, 0.7, { vol: 0.05, delay: 0.03 }); tone(1319, 1.1, { vol: 0.06, delay: 0.06 }) },
  scroll: () => { noise(0.22, { freq: 3500, q: 0.7, vol: 0.12, type: 'highpass' }); noise(0.18, { freq: 2500, vol: 0.1, delay: 0.12, type: 'highpass' }) },
  caught: () => { noise(0.5, { freq: 400, sweep: 2400, q: 4, vol: 0.22 }); tone(110, 0.5, { type: 'sawtooth', vol: 0.18, delay: 0.25, slide: 55 }) },
  tick: () => tone(1200, 0.04, { type: 'square', vol: 0.05 }),
  torch: () => { noise(0.8, { freq: 200, sweep: 1800, type: 'lowpass', vol: 0.35 }); tone(220, 0.8, { type: 'triangle', vol: 0.08, slide: 440 }) },
  punch: () => {
    noise(0.15, { freq: 1400, sweep: 300, q: 0.8, vol: 0.18 }) // whoosh
    noise(0.2, { freq: 180, type: 'lowpass', vol: 0.5, delay: 0.05 }) // thud
    tone(95, 0.22, { vol: 0.35, slide: 45, delay: 0.05 })
  },
  key: () => {
    [1319, 1760, 2349].forEach((f, i) => tone(f, 0.3, { type: 'triangle', vol: 0.13, delay: i * 0.06 }))
    noise(0.25, { freq: 6000, q: 0.5, type: 'highpass', vol: 0.06, delay: 0.05 })
  },
  // phantom close by: two sharp radar pings
  alert: () => { tone(1480, 0.09, { type: 'square', vol: 0.09 }); tone(1480, 0.09, { type: 'square', vol: 0.09, delay: 0.14 }) },
  vault: () => { tone(90, 0.5, { type: 'square', vol: 0.12, slide: 60 }); noise(0.12, { freq: 900, q: 6, vol: 0.25, delay: 0.25 }); noise(0.12, { freq: 700, q: 6, vol: 0.25, delay: 0.4 }) },
}

function startAmbience() {
  const c = audio()
  if (!c || !ambienceBus || !noiseBuffer || ambienceNodes.length) return
  // two slightly detuned low drones + slowly breathing filtered wind
  for (const [f, type] of [[55, 'sine'], [55.6, 'sine'], [82.4, 'triangle']] as const) {
    const o = c.createOscillator()
    o.type = type
    o.frequency.value = f
    const g = c.createGain()
    g.gain.value = type === 'triangle' ? 0.08 : 0.25
    o.connect(g).connect(ambienceBus)
    o.start()
    ambienceNodes.push(o)
  }
  const wind = c.createBufferSource()
  wind.buffer = noiseBuffer
  wind.loop = true
  const lp = c.createBiquadFilter()
  lp.type = 'lowpass'
  lp.frequency.value = 400
  const lfo = c.createOscillator()
  lfo.frequency.value = 0.07
  const lfoGain = c.createGain()
  lfoGain.gain.value = 250
  lfo.connect(lfoGain).connect(lp.frequency)
  const wg = c.createGain()
  wg.gain.value = 0.12
  wind.connect(lp).connect(wg).connect(ambienceBus)
  wind.start(); lfo.start()
  ambienceNodes.push(wind, lfo)
  ambienceBus.gain.setTargetAtTime(0.3, c.currentTime, 1.5)
}

function stopAmbience() {
  if (!ctx || !ambienceBus) return
  ambienceBus.gain.setTargetAtTime(0, ctx.currentTime, 0.4)
  const nodes = ambienceNodes
  ambienceNodes = []
  setTimeout(() => nodes.forEach(n => { try { n.stop() } catch { /* already stopped */ } }), 1500)
}

export function useSound() {
  const enabled = useState<boolean>('tq_sound', () => {
    if (import.meta.server) return true
    return localStorage.getItem('tq_sound') !== 'off'
  })
  const level = useState<number>('tq_volume', () => {
    if (import.meta.server) return 0.8
    const v = Number(localStorage.getItem('tq_volume'))
    return Number.isFinite(v) && v > 0 && v <= 1 ? v : 0.8
  })
  volume = level.value
  const ambience = useState<boolean>('tq_ambience', () => {
    if (import.meta.server) return false
    return localStorage.getItem('tq_ambience') === 'on' // off unless the player turns it on
  })

  function play(name: SoundName) {
    if (!enabled.value || import.meta.server) return
    const c = audio()
    if (!c) return
    if (c.state === 'suspended') c.resume()
    SOUNDS[name]()
  }

  function applyAmbience() {
    if (enabled.value && ambience.value) startAmbience()
    else stopAmbience()
  }

  function setEnabled(v: boolean) {
    enabled.value = v
    localStorage.setItem('tq_sound', v ? 'on' : 'off')
    if (master && ctx) master.gain.setTargetAtTime(v ? masterLevel() : 0, ctx.currentTime, 0.05)
    applyAmbience()
    if (v) play('click')
  }

  function setAmbience(v: boolean) {
    ambience.value = v
    localStorage.setItem('tq_ambience', v ? 'on' : 'off')
    audio()?.resume()
    applyAmbience()
  }

  function setVolume(v: number) {
    level.value = volume = Math.min(1, Math.max(0.05, v))
    localStorage.setItem('tq_volume', String(level.value))
    if (master && ctx && enabled.value) master.gain.setTargetAtTime(masterLevel(), ctx.currentTime, 0.05)
  }

  /** Call once (app.vue): unlock audio on the first click/key, then start the hum if it's on. */
  function install() {
    const unlock = () => {
      const c = audio()
      c?.resume()
      applyAmbience()
      window.removeEventListener('pointerdown', unlock)
      window.removeEventListener('keydown', unlock)
    }
    window.addEventListener('pointerdown', unlock)
    window.addEventListener('keydown', unlock)
  }

  return { enabled, ambience, level, play, setEnabled, setAmbience, setVolume, install }
}
