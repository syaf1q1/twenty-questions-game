<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

interface Line { who: 'you' | 'host' | 'scroll' | 'ghost' | 'key'; text: string }
interface Maze {
  id: string; category: string; status: 'playing' | 'won' | 'lost'; size: number; grid: string[]
  items: Record<string, '?' | 'C' | 'V' | 'K'>; seen: string; ghosts: [number, number][]; pos: [number, number]
  start: [number, number]; used: number; max: number; steps: number; seconds_left: number; time_limit: number
  torch_after: number; torch_used: boolean; torch_ready: boolean; torch: boolean; history: Line[]
  answer: string | null; score: number; paused: boolean; started: boolean
  hearts: number; max_hearts: number; keys: number; keys_total: number
  difficulty: Level; sight: number; ghost_ms: number; helpers: Helpers | null
}
import type { Level } from '~/components/LevelPicker.vue'
import type { Helpers } from '~/components/HelperCard.vue'

const LEVEL_NOTES: Record<Level, string> = {
  easy: 'Small maze · 1 key · 5 hearts · exit on map',
  medium: '3 keys · 3 hearts · 3 min',
  hard: 'Big maze · 4 keys · 2 hearts · ×1.5 points',
}
const POINTS: Record<Level, number> = { easy: 0.5, medium: 1, hard: 1.5 }
const level = ref<Level>('medium') // remembered in localStorage
const TORCH_MS = 5000
const GRACE_MS = 2000
const PUNCH_RANGE = 2 // cells (walking distance on the map, walls ignored)
const STUN_MS = 3000
const PUNCH_COOLDOWN = 3500
const DIRS: Record<string, [number, number]> = { U: [0, -1], D: [0, 1], L: [-1, 0], R: [1, 0] }
const ORDER = ['U', 'R', 'D', 'L'] as const // heading 0..3
const MOVE_EVERY = 120 // ms between steps while a key or the joystick is held
type View = 'adventure' | 'hedge'
type Control = 'up' | 'down' | 'left' | 'right'

const { api, user } = useAuth()
const { play: sound } = useSound()
let lastTick = -1
const game = ref<Maze | null>(null)
const loading = ref(true)
const busy = ref(false)
const error = ref('')
const text = ref('')
const pos = ref<[number, number]>([1, 1])
const seen = ref<Set<string>>(new Set())
const ghosts = ref<{ x: number; y: number; dx: number; dy: number; stunUntil?: number }[]>([])
const msLeft = ref(0)
const torchUntil = ref(0)
const now = ref(Date.now())
const confetti = ref(0)
const flash = ref(false)
const punchAt = ref(0)
const hurtAt = ref(0)
const punchCharge = computed(() => Math.min(1, (now.value - punchAt.value) / PUNCH_COOLDOWN))
const vaultReady = computed(() => !!game.value && game.value.keys >= game.value.keys_total)
const sealed = computed(() => here.value === 'V' && !vaultReady.value)
const celebrate = useState<boolean>('tq_celebrate', () => false)
// view, facing, map and full screen: all on top of the same game state, so none of them resets anything
const view = ref<View>('adventure')
const heading = ref(2)
const mapOpen = ref(false)
const stage = ref<HTMLElement | null>(null)
const full = ref(false)
const pseudoFull = ref(false) // phones that can't make an element full screen get a fixed, window-sized stage
const toast = ref<Line | null>(null)
let toastTimer: ReturnType<typeof setTimeout> | undefined
let lastMoveAt = 0
let pending = ''
let deadline = 0
let safeUntil = 0
let syncTimer: ReturnType<typeof setTimeout> | undefined
let ghostTimer: ReturnType<typeof setInterval> | undefined
let clockTimer: ReturnType<typeof setInterval> | undefined

const playing = computed(() => game.value?.status === 'playing')
const paused = computed(() => playing.value && !!game.value?.paused)
/** Playing and the clock is running: the only time you can move and ghosts hunt. */
const live = computed(() => playing.value && !paused.value)
const key = (x: number, y: number) => `${x},${y}`
const here = computed(() => game.value?.items[key(...pos.value)])
const torchOn = computed(() => torchUntil.value > now.value)
const timeText = computed(() => {
  const s = Math.ceil(msLeft.value / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
})
const lowTime = computed(() => playing.value && msLeft.value <= 30_000)
const movesToTorch = computed(() => (game.value ? Math.max(0, game.value.torch_after - game.value.used) : 0))
const log = computed(() => (game.value?.history ?? []).slice(-6))
/** Points you'd get if your next move opened the vault (same formula as the server). */
const liveScore = computed(() => {
  const g = game.value
  if (!g) return 0
  if (g.status === 'won') return g.score
  if (g.status === 'lost') return 0
  const used = g.used + 1
  const base = Math.max(10, 100 - (used - 1) * 5) + Math.min(30, Math.floor(msLeft.value / 6000))
  return Math.round(base * (POINTS[g.difficulty] ?? 1))
})
const sight = computed(() => game.value?.sight ?? 2)
const minutes = computed(() => (game.value ? Math.round(game.value.time_limit / 60 * 10) / 10 : 3))

// ---------- phantom warning ----------
// Walking distance (through open paths) from you to the nearest phantom that isn't stunned.
// Within WARN_STEPS the radar rim turns red, a banner says where it is coming from and a ping sounds.
const WARN_STEPS = 4
const threat = computed(() => {
  const g = game.value
  if (!g || !live.value || !ghosts.value.length) return null
  const t = now.value
  const hunting = ghosts.value.filter(o => !((o.stunUntil ?? 0) > t))
  if (!hunting.length) return null
  const [px, py] = pos.value
  const dist = new Map<string, number>([[key(px, py), 0]])
  const queue: [number, number][] = [[px, py]]
  while (queue.length) {
    const [x, y] = queue.shift()!
    const d = dist.get(key(x, y))!
    if (d >= WARN_STEPS) continue
    for (const [dx, dy] of Object.values(DIRS)) {
      const nx = x + dx, ny = y + dy
      if (g.grid[ny]?.[nx] !== '.' || dist.has(key(nx, ny))) continue
      dist.set(key(nx, ny), d + 1)
      queue.push([nx, ny])
    }
  }
  let best: { steps: number; x: number; y: number } | null = null
  for (const o of hunting) {
    const d = dist.get(key(o.x, o.y))
    if (d !== undefined && (!best || d < best.steps)) best = { steps: d, x: o.x, y: o.y }
  }
  if (!best) return null
  return { steps: best.steps, where: directionTo(best.x - px, best.y - py) }
})
/** Where a phantom is: map directions in the adventure view, relative to you in the hedge view. */
function directionTo(dx: number, dy: number) {
  if (!dx && !dy) return 'right here'
  const side = Math.abs(dx) >= Math.abs(dy) ? (dx > 0 ? 1 : 3) : (dy > 0 ? 2 : 0) // 0 up, 1 right, 2 down, 3 left
  if (view.value === 'hedge') return ['ahead', 'on your right', 'behind you', 'on your left'][(side - heading.value + 4) % 4]!
  return ['to the north', 'to the east', 'to the south', 'to the west'][side]!
}
const danger = computed(() => (threat.value ? 1 - (threat.value.steps - 1) / WARN_STEPS : 0))
let lastAlert = 0
watch(threat, (t, old) => {
  // ping when a phantom comes into range or gets closer (not more than about once a second)
  if (!t || (old && t.steps >= old.steps) || Date.now() - lastAlert < 900) return
  lastAlert = Date.now()
  sound('alert')
})

function near(x: number, y: number) {
  return Math.abs(x - pos.value[0]) + Math.abs(y - pos.value[1]) <= sight.value
}

function look() {
  const [px, py] = pos.value
  const r = sight.value
  for (let y = py - r; y <= py + r; y++)
    for (let x = px - r; x <= px + r; x++)
      if (near(x, y)) seen.value.add(key(x, y))
}

/** Take the server's word for everything after each request. */
function adopt(g: Maze, resetGhosts = false) {
  const wasPlaying = game.value?.status === 'playing'
  // a new scroll in the log means one was just picked up
  const sameGame = game.value?.id === g.id
  const newLines = sameGame ? g.history.slice(game.value!.history.length) : []
  if (newLines.some(l => l.who === 'scroll')) sound('scroll')
  if (newLines.some(l => l.who === 'key')) sound('key')
  if (newLines.length) showToast(newLines[newLines.length - 1]!)
  // sent back to the start (caught or a wrong guess) or a new maze: in the hedge view, face an open path
  const jumped = Math.abs(g.pos[0] - pos.value[0]) + Math.abs(g.pos[1] - pos.value[1]) > 1
  game.value = g
  pos.value = [...g.pos]
  if (resetGhosts || jumped) faceOpen()
  const s = new Set<string>()
  for (let i = 0; i < g.seen.length; i++) if (g.seen[i] === '1') s.add(key(i % g.size, Math.floor(i / g.size)))
  seen.value = s
  look()
  deadline = Date.now() + g.seconds_left * 1000
  msLeft.value = g.seconds_left * 1000
  if (g.torch) torchUntil.value = Date.now() + TORCH_MS
  if (resetGhosts) {
    ghosts.value = g.ghosts.map(([x, y]) => ({ x, y, dx: 0, dy: 0 }))
    protect()
  }
  if (wasPlaying && g.status === 'lost') sound('lose')
  if (wasPlaying && g.status === 'won') {
    sound('vault')
    setTimeout(() => sound('win'), 450)
    confetti.value++
    celebrate.value = true
    setTimeout(() => (celebrate.value = false), 5000)
  }
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api<{ game: Maze | null }>('/maze/current')
    const saved = localStorage.getItem('tq_level') as Level | null
    if (saved && saved in LEVEL_NOTES) level.value = saved
    adopt(res.game ?? await api<Maze>('/maze', { method: 'POST', body: { difficulty: level.value } }), true)
    if (res.game) level.value = res.game.difficulty
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

async function newGame() {
  busy.value = true
  error.value = ''
  pending = ''
  try {
    adopt(await api<Maze>('/maze', { method: 'POST', body: { difficulty: level.value } }), true)
    text.value = ''
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}

/** Picking a level on the Start cover swaps the unstarted maze for one at that level. */
async function setLevel(l: Level) {
  if (busy.value || l === level.value) return
  level.value = l
  localStorage.setItem('tq_level', l)
  if (game.value && playing.value && !game.value.started) await newGame()
}

/** Easy mode: clicking a possible answer fills it in (at the exit it's ready to send). */
function pickAnswer(name: string) {
  text.value = name
}

// Full screen hides the side panel, so on Easy the beginner help is shown inside the game (it can be folded away).
// On small screens (phones) both start folded so they don't cover the maze; one tap opens them.
const roomy = typeof window !== 'undefined' && window.innerWidth > 860 && window.innerHeight > 560
const helpOpen = ref(roomy)
const logOpen = ref(roomy)   // the message log, for the same reason
const WHO: Record<string, string> = { host: 'Host', scroll: 'Scroll', ghost: 'Phantom', key: 'Key' }
function pickInGame(name: string, e: Event) {
  pickAnswer(name)
  ;(e.currentTarget as HTMLElement).blur() // keep the arrow keys walking, not moving focus between buttons
}

// phantoms step faster on hard and slower on easy
let ghostEvery = 0
function startGhosts() {
  const ms = game.value?.ghost_ms ?? 600
  if (ms === ghostEvery) return
  ghostEvery = ms
  clearInterval(ghostTimer)
  ghostTimer = setInterval(moveGhosts, ms)
}
watch(() => game.value?.ghost_ms, startGhosts)

/** Send the walked steps (and maybe an action) to the server. */
async function sync(action: 'move' | 'ask' | 'guess' | 'torch' | 'caught' | 'start' | 'pause' = 'move', body: { text?: string } = {}) {
  if (!game.value) return
  clearTimeout(syncTimer)
  const steps = pending
  pending = ''
  if (action === 'move' && !steps) return
  const quiet = action === 'move'
  if (!quiet) busy.value = true
  try {
    const g = await api<Maze>(`/maze/${game.value.id}/act`, { method: 'POST', body: { action, steps, ...body } })
    // keep any steps walked while this request was in flight
    const extra = pending
    adopt(g)
    if (g.status === 'playing') {
      if (action === 'ask') {
        const a = (g.history[g.history.length - 1]?.text ?? '').toLowerCase()
        sound(a === 'yes' ? 'yes' : a === 'no' ? 'no' : 'maybe')
      } else if (action === 'guess') sound('wrong')
      else if (action === 'torch') sound('torch')
    }
    for (const s of extra) walk(s, false)
    pending = extra
    if (action === 'ask' || action === 'guess') text.value = ''
    error.value = ''
  } catch (err) {
    error.value = errorMessage(err)
    if (game.value) adopt(await api<Maze>(`/maze/${game.value.id}`).catch(() => game.value!))
  } finally {
    if (!quiet) busy.value = false
  }
}

function showToast(line: Line) {
  toast.value = line
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = null), 4500)
}

const isOpen = (h: number) => {
  const [dx, dy] = DIRS[ORDER[h]!]!
  return game.value?.grid[pos.value[1] + dy]?.[pos.value[0] + dx] === '.'
}
/** Hedge view: if you'd be staring into a hedge, turn to the first open way (right, left, then back). */
function faceOpen() {
  if (isOpen(heading.value)) return
  for (const turn of [1, 3, 2]) {
    const h = (heading.value + turn) % 4
    if (isOpen(h)) { heading.value = h; return }
  }
}

function setView(v: View) {
  if (view.value === v) return
  view.value = v
  localStorage.setItem('tq_maze_view', v)
  sound('click')
  if (v === 'hedge') faceOpen()
}

/**
 * One control, two meanings. Adventure: up/down/left/right move on the map.
 * Hedge (camera behind you): up walks forward, down steps back, left/right turn 90 degrees.
 */
function control(k: Control) {
  if (!live.value) return
  if (view.value === 'adventure') {
    step(({ up: 'U', down: 'D', left: 'L', right: 'R' } as const)[k])
    return
  }
  if (k === 'left' || k === 'right') {
    heading.value = (heading.value + (k === 'right' ? 1 : 3)) % 4
    return
  }
  step(ORDER[k === 'up' ? heading.value : (heading.value + 2) % 4]!)
}

function walk(dir: string, record = true) {
  const g = game.value
  if (!g) return false
  const [dx, dy] = DIRS[dir]!
  const nx = pos.value[0] + dx
  const ny = pos.value[1] + dy
  if (g.grid[ny]?.[nx] !== '.' ) return false
  pos.value = [nx, ny]
  look()
  if (record) pending += dir
  return true
}

function step(dir: string) {
  if (!live.value || busy.value) return
  if (!walk(dir)) return
  if (view.value === 'adventure') heading.value = ORDER.indexOf(dir as typeof ORDER[number])
  sound('step')
  if (here.value === '?' || here.value === 'V') sound('stone')
  checkCaught()
  if (here.value === 'C' || here.value === 'K') sync() // the server hands out the scroll's clue or the key
  else {
    clearTimeout(syncTimer)
    syncTimer = setTimeout(() => sync(), pending.length >= 15 ? 0 : 1200)
  }
}

const safe = ref(false)
function protect() {
  safeUntil = Date.now() + GRACE_MS
  safe.value = true
  setTimeout(() => (safe.value = Date.now() < safeUntil), GRACE_MS + 50)
}

function checkCaught() {
  if (!live.value || Date.now() < safeUntil || busy.value) return
  if (here.value === '?' || here.value === 'V') return // stones and the vault are safe spots
  const t = Date.now()
  if (!ghosts.value.some(o => o.x === pos.value[0] && o.y === pos.value[1] && !((o.stunUntil ?? 0) > t))) return
  protect()
  hurtAt.value = t
  // like the arcade: ghosts go home so they can't camp the start
  ghosts.value = game.value!.ghosts.map(([x, y]) => ({ x, y, dx: 0, dy: 0 }))
  flash.value = true
  setTimeout(() => (flash.value = false), 400)
  sound('caught')
  sync('caught')
}

function moveGhosts() {
  const g = game.value
  if (!g || !live.value) return
  const t = Date.now()
  for (const o of ghosts.value) {
    if ((o.stunUntil ?? 0) > t) continue // stunned phantoms stay put
    const open = Object.values(DIRS).filter(([dx, dy]) => g.grid[o.y + dy]?.[o.x + dx] === '.')
    // don't turn straight back unless it's a dead end
    let options = open.filter(([dx, dy]) => !(dx === -o.dx && dy === -o.dy))
    if (!options.length) options = open
    let pick = options[Math.floor(Math.random() * options.length)]!
    if (Math.random() < 0.35) // sometimes chase you
      pick = [...options].sort((a, b) =>
        Math.abs(o.x + a[0] - pos.value[0]) + Math.abs(o.y + a[1] - pos.value[1])
        - (Math.abs(o.x + b[0] - pos.value[0]) + Math.abs(o.y + b[1] - pos.value[1])))[0]!
    o.x += pick[0]; o.y += pick[1]; o.dx = pick[0]; o.dy = pick[1]
  }
  checkCaught()
}

function tickClock() {
  now.value = Date.now()
  if (!live.value) return
  msLeft.value = Math.max(0, deadline - Date.now())
  // clock ticks during the last 10 seconds
  const sec = Math.ceil(msLeft.value / 1000)
  if (sec <= 10 && sec > 0 && sec !== lastTick) { lastTick = sec; sound('tick') }
  if (msLeft.value === 0 && !busy.value) {
    busy.value = true
    api<Maze>(`/maze/${game.value!.id}`).then(g => adopt(g)).finally(() => (busy.value = false))
  }
}

/** Start, pause or resume. Steps walked so far are sent first so the server is up to date. */
async function toggle() {
  if (!playing.value || busy.value) return
  const starting = paused.value
  if (!starting && pending) await sync()
  sound(starting ? 'send' : 'click')
  await sync(starting ? 'start' : 'pause')
  if (starting) protect() // a moment of safety right after you start
}

/** Leaving the tab or the page pauses the game so the clock doesn't run out behind your back. */
function autoPause() {
  if (live.value && !busy.value) {
    if (pending) sync().then(() => sync('pause'))
    else sync('pause')
  }
}
function onVisibility() {
  if (document.hidden) autoPause()
}

/** Punch: stuns every phantom within reach for a few seconds. */
function punch() {
  if (!live.value) return
  if (punchCharge.value < 1) { // still recharging: say so instead of doing nothing
    sound('tick')
    punchDenied.value++
    return
  }
  const t = Date.now()
  punchAt.value = t
  now.value = t
  sound('punch')
  const [px, py] = pos.value
  const grid = game.value!.grid
  for (const o of ghosts.value) {
    if (Math.abs(o.x - px) + Math.abs(o.y - py) > PUNCH_RANGE) continue
    o.stunUntil = t + STUN_MS
    // knock it back one cell, away from you, if that cell is open
    const dx = Math.sign(o.x - px)
    const dy = Math.sign(o.y - py)
    const away = Math.abs(o.x - px) >= Math.abs(o.y - py) && dx ? [dx, 0] : dy ? [0, dy] : [dx || 1, 0]
    if (grid[o.y + away[1]!]?.[o.x + away[0]!] === '.') { o.x += away[0]!; o.y += away[1]! }
  }
}
const punchDenied = ref(0) // bumps the punch button when you press it too early

function send() {
  const value = text.value.trim()
  if (value.length < 2) { error.value = 'Type at least 2 characters.'; return }
  sound('send')
  sync(here.value === 'V' ? 'guess' : 'ask', { text: value })
}

function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) {
    if (e.key === 'Escape') t.blur()
    return
  }
  if (e.key === 'Escape') {
    if (mapOpen.value) { mapOpen.value = false; return }
    if (pseudoFull.value) { pseudoFull.value = false; return } // real full screen is closed by the browser itself
  }
  if (e.key === 'm' || e.key === 'M') { mapOpen.value = !mapOpen.value; return }
  if ((e.key === 't' || e.key === 'T') && game.value?.torch_ready && live.value && !busy.value) { sync('torch'); return }
  if (e.key === 'v' || e.key === 'V') { setView(view.value === 'adventure' ? 'hedge' : 'adventure'); return }
  if (e.key === 'p' || e.key === 'P' || (e.key === ' ' && paused.value)) {
    e.preventDefault()
    toggle()
    return
  }
  if (e.key === ' ' || e.key === 'f' || e.key === 'F') { e.preventDefault(); if (!e.repeat) punch(); return }
  const k = ({ ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right', w: 'up', s: 'down', a: 'left', d: 'right',
    W: 'up', S: 'down', A: 'left', D: 'right' } as Record<string, Control>)[e.key]
  if (!k) return
  e.preventDefault()
  const turning = view.value === 'hedge' && (k === 'left' || k === 'right')
  if (turning && e.repeat) return // one held key = one 90 degree turn
  if (e.repeat && Date.now() - lastMoveAt < MOVE_EVERY) return
  lastMoveAt = Date.now()
  control(k)
}

// Swipe on the maze to move. A longer swipe walks more cells (one per cell length, up to 6).
let touchStart: { x: number; y: number } | null = null
function onTouchStart(e: TouchEvent) {
  const t = e.touches[0]
  touchStart = t ? { x: t.clientX, y: t.clientY } : null
}
function onTouchEnd(e: TouchEvent) {
  const t = e.changedTouches[0]
  if (!touchStart || !t) return
  const dx = t.clientX - touchStart.x
  const dy = t.clientY - touchStart.y
  touchStart = null
  const dist = Math.max(Math.abs(dx), Math.abs(dy))
  if (dist < 20) return // a tap, not a swipe
  const k: Control = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up')
  if (view.value === 'hedge' && (k === 'left' || k === 'right')) { control(k); return } // a sideways swipe turns
  const cellPx = 40 // a swipe of about 40px walks one cell
  const count = Math.min(6, Math.max(1, Math.round(dist / cellPx)))
  for (let i = 0; i < count; i++) {
    const before = pos.value.join(',')
    control(k)
    if (pos.value.join(',') === before || here.value) break // hit a wall or reached a stone/scroll/vault
  }
}

// ---------- on-screen joystick (works with touch and mouse) ----------
const joy = reactive({ active: false, x: 0, y: 0 })
let joyDir: Control | null = null
let joyTimer: ReturnType<typeof setInterval> | undefined
let joyEl: HTMLElement | null = null
function joyStart(e: PointerEvent) {
  joyEl = e.currentTarget as HTMLElement
  joy.active = true
  try { joyEl.setPointerCapture(e.pointerId) } catch { /* keeps working without capture */ }
  joyMove(e)
}
function joyMove(e: PointerEvent) {
  if (!joy.active || !joyEl) return
  const r = joyEl.getBoundingClientRect()
  let dx = e.clientX - (r.left + r.width / 2)
  let dy = e.clientY - (r.top + r.height / 2)
  const max = r.width / 2 - 16
  const len = Math.hypot(dx, dy)
  if (len > max) { dx *= max / len; dy *= max / len }
  joy.x = dx
  joy.y = dy
  const k: Control | null = len < max * 0.35 ? null : Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'right' : 'left') : (dy > 0 ? 'down' : 'up')
  if (k === joyDir) return
  joyDir = k
  clearInterval(joyTimer)
  if (!k) return
  control(k)
  const turning = view.value === 'hedge' && (k === 'left' || k === 'right')
  joyTimer = setInterval(() => control(k), turning ? 450 : MOVE_EVERY + 20)
}
function joyEnd() {
  joy.active = false
  joy.x = joy.y = 0
  joyDir = null
  clearInterval(joyTimer)
}

// ---------- full screen ----------
async function toggleFull() {
  if (full.value || pseudoFull.value) {
    if (document.fullscreenElement) await document.exitFullscreen().catch(() => {})
    pseudoFull.value = false
    return
  }
  const el = stage.value
  if (el?.requestFullscreen && document.fullscreenEnabled) {
    try {
      await el.requestFullscreen({ navigationUI: 'hide' })
      return
    } catch { /* fall back below */ }
  }
  pseudoFull.value = true
}
function onFsChange() {
  full.value = !!stage.value && document.fullscreenElement === stage.value
}

onMounted(() => {
  load()
  window.addEventListener('keydown', onKey)
  document.addEventListener('visibilitychange', onVisibility)
  document.addEventListener('fullscreenchange', onFsChange)
  if (localStorage.getItem('tq_maze_view') === 'hedge') view.value = 'hedge'
  startGhosts()
  clockTimer = setInterval(tickClock, 250)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  document.removeEventListener('visibilitychange', onVisibility)
  document.removeEventListener('fullscreenchange', onFsChange)
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {})
  clearInterval(ghostTimer); clearInterval(clockTimer); clearTimeout(syncTimer); clearInterval(joyTimer); clearTimeout(toastTimer)
  autoPause()
  celebrate.value = false
})
</script>

<template>
  <div>
    <Confetti :fire="confetti" />
    <div v-if="loading" class="card">Building your maze…</div>
    <div v-else-if="!game" class="card">
      <p>Could not load a maze.</p>
      <div v-if="error" class="alert error">{{ error }}</div>
      <button class="btn" @click="load">Try again</button>
    </div>
    <div v-else class="maze-page">
      <section class="card maze-card" :class="{ flash }">
        <!-- the window-sized fallback moves the stage to <body> so no card or blur effect can box it in -->
        <Teleport to="body" :disabled="!pseudoFull">
        <div
          ref="stage" class="stage" :class="{ hurt: flash, 'is-full': full || pseudoFull, 'pseudo-full': pseudoFull }" role="application"
          :aria-label="view === 'hedge'
            ? 'Hedge maze, seen from behind your hero. W or up walks forward, S steps back, A and D turn. Space punches, M opens the map.'
            : 'Adventure view of the maze. Move with the arrow keys or WASD. Space punches, M opens the map.'"
          @touchstart.passive="onTouchStart" @touchend="onTouchEnd"
        >
          <ClientOnly>
            <MazeScene
              :view="view" :grid="game.grid" :size="game.size" :pos="pos" :heading="heading" :start="game.start"
              :ghosts="ghosts" :items="game.items" :seen="seen" :sight="sight" :torch="torchOn" :over="!playing"
              :avatar="user?.avatar" :safe="safe" :punch-at="punchAt" :hurt-at="hurtAt" :vault-ready="vaultReady"
            />
          </ClientOnly>

          <!-- game HUD over the 3D view -->
          <div class="hud">
            <div class="hud-left">
              <div class="hearts" :aria-label="`${game.hearts} of ${game.max_hearts} hearts`">
                <svg v-for="n in game.max_hearts" :key="n" viewBox="0 0 24 24" :class="{ lost: n > game.hearts }" aria-hidden="true">
                  <path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.3 3 4.5 6.6 4.5c2.1 0 3.6 1.2 5.4 3.2 1.8-2 3.3-3.2 5.4-3.2 3.6 0 5.7 3.8 4.2 7.2C19.5 16.4 12 21 12 21z" />
                </svg>
              </div>
              <div class="chip score" :title="game.status === 'won' ? 'Your score' : 'Points if your next move opens the vault'">
                <span>Score</span><b>{{ liveScore }}</b>
              </div>
              <button class="minimap-btn" type="button" title="Open the map (M)" aria-label="Open the large map" @click="mapOpen = true">
                <ClientOnly>
                  <MiniMap
                    :grid="game.grid" :size="game.size" :pos="pos" :heading="heading" :start="game.start" :seen="seen"
                    :items="game.items" :ghosts="ghosts" :sight="sight" :reveal="torchOn || !playing" :theme="view"
                    radar :danger="danger"
                  />
                </ClientOnly>
                <small>Map · M</small>
              </button>
              <Transition name="warn">
                <div v-if="threat" class="ghost-warn" role="alert">
                  <span class="warn-icon" aria-hidden="true">⚠</span>
                  <span>
                    <b>{{ threat.steps <= 1 ? 'Phantom next to you!' : 'Phantom nearby!' }}</b>
                    {{ threat.steps }} {{ threat.steps === 1 ? 'step' : 'steps' }} {{ threat.where }}<template v-if="threat.steps <= 2"> · punch it!</template>
                  </span>
                </div>
              </Transition>
            </div>

            <div class="hud-time" :class="{ low: lowTime }">{{ timeText }}</div>

            <div class="hud-right">
              <div class="tools">
                <button class="tool view-switch" type="button" :title="`Switch to the ${view === 'adventure' ? 'hedge maze' : 'adventure'} view (V)`"
                        @click="setView(view === 'adventure' ? 'hedge' : 'adventure')">
                  <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h13l-3.5-3.5M20 16H7l3.5 3.5" /></svg>
                  <span>{{ view === 'adventure' ? 'Hedge maze' : 'Adventure' }}</span>
                </button>
                <button class="tool" type="button" :title="full || pseudoFull ? 'Exit full screen (Esc)' : 'Full screen'"
                        :aria-label="full || pseudoFull ? 'Exit full screen' : 'Full screen'" @click="toggleFull">
                  <svg v-if="full || pseudoFull" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" /></svg>
                  <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></svg>
                </button>
                <button v-if="playing" class="tool" type="button" :disabled="busy" :aria-label="live ? 'Pause (P)' : 'Resume (P)'" :title="live ? 'Pause (P)' : 'Resume (P)'" @click="toggle">
                  <svg v-if="live" viewBox="0 0 24 24" aria-hidden="true"><path class="solid" d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" /></svg>
                  <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path class="solid" d="M8 5.5v13l10.5-6.5z" /></svg>
                </button>
              </div>
              <div v-if="game.keys_total" class="keys-plaque" :class="{ done: vaultReady }">
                <span>Keys</span>
                <b>
                  <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="7.5" cy="12" r="4" /><path d="M11.5 12H21M17 12v3.5M20 12v2.5" /></svg>
                  {{ game.keys }}/{{ game.keys_total }}
                </b>
              </div>
              <div v-if="(full || pseudoFull) && game.helpers && playing" class="fs-help" :class="{ open: helpOpen }"
                   @touchstart.stop @touchend.stop>
                <button type="button" class="fs-help-head" :aria-expanded="helpOpen" @click="helpOpen = !helpOpen; ($event.currentTarget as HTMLElement).blur()">
                  🌱 Beginner help <span aria-hidden="true">{{ helpOpen ? '▾' : '▸' }}</span>
                </button>
                <template v-if="helpOpen">
                  <div class="fs-help-facts">Starts with <b>{{ game.helpers.first_letter }}</b> · <b>{{ game.helpers.length }}</b> letters</div>
                  <div class="pick-row">
                    <button v-for="c in game.helpers.choices" :key="c" type="button" class="pick-chip" :class="{ chosen: text === c }"
                            :disabled="busy" @click="pickInGame(c, $event)">{{ c }}</button>
                  </div>
                  <small v-if="text && game.helpers.choices.includes(text) && here !== 'V'">“{{ text }}” is ready. Walk to the ⭐ exit and press Guess.</small>
                  <small v-else-if="here !== 'V'">Pick one, then walk to the ⭐ exit.</small>
                </template>
              </div>
              <div v-if="full || pseudoFull" class="fs-help fs-log" :class="{ open: logOpen }" @touchstart.stop @touchend.stop>
                <button type="button" class="fs-help-head" :aria-expanded="logOpen" @click="logOpen = !logOpen; ($event.currentTarget as HTMLElement).blur()">
                  💬 Messages <span aria-hidden="true">{{ logOpen ? '▾' : '▸' }}</span>
                </button>
                <div v-if="logOpen" class="fs-log-lines" aria-live="polite">
                  <div v-if="!log.length" class="fs-log-empty">Questions, answers and clues appear here.</div>
                  <div v-for="(l, i) in log" :key="i" class="log-line" :class="l.who">
                    <b>{{ l.who === 'you' ? (user?.username || 'You') : WHO[l.who] }}</b> {{ l.text }}
                  </div>
                </div>
              </div>
            </div>

            <!-- latest message from the host, a scroll, a key or a phantom -->
            <Transition name="toast">
              <div v-if="toast && !((full || pseudoFull) && logOpen)" :key="toast.text" class="toast" :class="toast.who">
                <b>{{ { you: user?.username || 'You', host: 'Host', scroll: 'Scroll', ghost: 'Phantom', key: 'Key' }[toast.who] }}</b> {{ toast.text }}
              </div>
            </Transition>

            <!-- ask or guess right in the game when you stand on a crystal or at the vault -->
            <div v-if="playing && sealed" class="interact vault">
              <b>🔒 The exit is sealed</b>
              <p>Find all {{ game.keys_total }} keys first. You have {{ game.keys }}.</p>
            </div>
            <div v-else-if="playing && (here === '?' || here === 'V')" class="interact" :class="here === 'V' ? 'vault' : 'stone'"
                 @touchstart.stop @touchend.stop>
              <b>{{ here === 'V' ? '🗝 The exit: name the secret' : '❓ Crystal: ask one yes/no question' }}</b>
              <form class="composer" @submit.prevent="send">
                <input v-model="text" maxlength="200" :disabled="busy" autocomplete="off"
                       :placeholder="here === 'V' ? 'Your guess' : 'Is it bigger than a car?'" @input="error = ''">
                <button class="btn" :disabled="busy">{{ busy ? '…' : here === 'V' ? 'Guess' : 'Ask' }}</button>
              </form>
              <div v-if="here === 'V' && game.helpers" class="pick-row">
                <button v-for="c in game.helpers.choices" :key="c" type="button" class="pick-chip" :disabled="busy" @click="pickAnswer(c)">{{ c }}</button>
              </div>
              <p>{{ here === 'V' ? 'Costs a move. A wrong guess sends you back to the start.' : 'Costs a move. The crystal fades after one question.' }}</p>
              <div v-if="error" class="interact-error">{{ error }}</div>
            </div>

            <!-- joystick -->
            <div
              v-if="playing" class="joystick" :class="{ active: joy.active }" aria-hidden="true"
              @pointerdown.prevent="joyStart" @pointermove="joyMove" @pointerup="joyEnd" @pointercancel="joyEnd"
              @touchstart.stop @touchend.stop
            >
              <span class="ring" />
              <i v-for="a in ['up', 'right', 'down', 'left']" :key="a" class="arrow" :class="a" />
              <span class="knob" :style="{ transform: `translate(${joy.x}px, ${joy.y}px)` }" />
            </div>

            <!-- action buttons -->
            <div v-if="playing" class="actions" @touchstart.stop @touchend.stop>
              <button class="action torch" type="button" :disabled="!live || !game.torch_ready || busy"
                      :title="game.torch_used ? 'Torch used' : game.torch_ready ? 'Light the whole maze (T)' : `Torch unlocks in ${movesToTorch} moves`"
                      aria-label="Light the torch" @click="sync('torch')">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path class="solid" d="M12 2c2.5 3 4 5 4 7.2A4 4 0 0 1 12 13a4 4 0 0 1-4-3.8C8 7 9.6 5.2 12 2z" /><path d="M10 14h4l-1 8h-2z" /></svg>
                <small>{{ game.torch_used ? 'Used' : game.torch_ready ? 'Torch' : movesToTorch }}</small>
              </button>
              <button
                :key="`punch-${punchDenied}`" class="action punch" type="button" :class="{ denied: punchDenied }" :disabled="!live"
                :style="{ '--charge': punchCharge }" :aria-label="punchCharge < 1 ? 'Punch recharging' : 'Punch (Space)'" @click="punch"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M7 11V8a1.6 1.6 0 0 1 3.2 0v2.5M10.2 10V6.8a1.6 1.6 0 0 1 3.2 0V10M13.4 10V7.4a1.6 1.6 0 0 1 3.2 0V11M16.6 11V9.4a1.6 1.6 0 0 1 3.2 0v4.2a6.6 6.6 0 0 1-6.6 6.6h-1.4a6 6 0 0 1-5.3-3.2L4.7 14a1.7 1.7 0 0 1 2.9-1.8L9 14" />
                </svg>
                <small>Space</small>
              </button>
            </div>
          </div>

          <!-- the large map -->
          <Transition name="veil">
            <div v-if="mapOpen" class="map-overlay" @click.self="mapOpen = false">
              <div class="map-panel">
                <header>
                  <span class="eyebrow">Map of the maze</span>
                  <button class="tool" type="button" aria-label="Close the map" @click="mapOpen = false">
                    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
                  </button>
                </header>
                <div class="map-big">
                  <MiniMap
                    :grid="game.grid" :size="game.size" :pos="pos" :heading="heading" :start="game.start" :seen="seen"
                    :items="game.items" :ghosts="ghosts" :sight="sight" :reveal="torchOn || !playing" :theme="view" large
                  />
                </div>
                <ul class="legend">
                  <li><i class="lg you" />You</li><li><i class="lg start" />Start</li><li><i class="lg exit" />Exit</li>
                  <li><i class="lg key" />Key</li><li><i class="lg crystal" />Crystal</li><li><i class="lg scroll" />Scroll</li>
                  <li><i class="lg phantom" />Phantom</li><li><i class="lg fog" />Unexplored</li>
                </ul>
              </div>
            </div>
          </Transition>

          <Transition name="veil">
            <div v-if="paused" class="veil">
              <span class="eyebrow">{{ game.started ? 'Paused' : 'The maze awaits' }}</span>
              <h2>{{ game.started ? 'Catch your breath.' : 'Ready when you are.' }}</h2>
              <p v-if="!game.started">
                Find {{ game.keys_total === 1 ? 'the key' : `${game.keys_total} keys` }}, then the exit.
                {{ game.max_hearts }} hearts, {{ minutes }} minutes. Punch the phantoms if they get close.
              </p>
              <LevelPicker v-if="!game.started" dark :model-value="level" :notes="LEVEL_NOTES" :disabled="busy" @update:model-value="setLevel" />
              <p v-else>{{ timeText }} left · {{ game.used }} / {{ game.max }} moves · {{ game.hearts }} {{ game.hearts === 1 ? 'heart' : 'hearts' }}</p>
              <div class="view-pick" role="radiogroup" aria-label="Choose a view">
                <button type="button" role="radio" :aria-checked="view === 'adventure'" :class="{ on: view === 'adventure' }" @click="setView('adventure')">
                  <b>Adventure</b><small>Ruins in a meadow, map-style controls</small>
                </button>
                <button type="button" role="radio" :aria-checked="view === 'hedge'" :class="{ on: view === 'hedge' }" @click="setView('hedge')">
                  <b>Hedge maze</b><small>Behind your hero, walk and turn</small>
                </button>
              </div>
              <button class="btn start-btn" :disabled="busy" @click="toggle">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg>
                {{ game.started ? 'Resume' : 'Start' }}
              </button>
              <small>or press Space</small>
            </div>
          </Transition>
        </div>
        </Teleport>
      </section>

      <aside class="side">
        <div v-if="game.status === 'won'" class="result won">
          <h2>🎉 Vault opened!</h2>
          <div class="big">{{ game.answer }}</div>
          <p>{{ game.used }} {{ game.used === 1 ? 'move' : 'moves' }} · {{ Math.round(game.time_limit - game.seconds_left) }}s · <b>+{{ game.score }} points</b></p>
          <button class="btn good" :disabled="busy" @click="newGame">New maze</button>
        </div>
        <div v-else-if="game.status === 'lost'" class="result lost">
          <h2>{{ game.hearts === 0 ? 'Out of hearts' : msLeft === 0 ? 'Time is up' : 'Out of moves' }}</h2>
          <p>The answer was <b style="text-transform:capitalize">{{ game.answer }}</b>.</p>
          <button class="btn" :disabled="busy" @click="newGame">Try another maze</button>
        </div>

        <button v-if="playing" class="btn ghost block clock-btn" :class="{ running: live }" :disabled="busy" @click="toggle">
          <svg v-if="live" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg>
          {{ live ? 'Pause' : game.started ? 'Resume' : 'Start' }}
          <kbd>P</kbd>
        </button>

        <div class="card stats">
          <div><span>Level</span><b class="level-badge" :class="game.difficulty">{{ game.difficulty }}</b></div>
          <div><span>Category</span><b style="text-transform:capitalize">{{ game.category }}</b></div>
          <div><span>Moves</span><b>{{ game.used }} / {{ game.max }}</b></div>
          <div><span>Time</span><b :class="{ low: lowTime }">{{ timeText }}</b></div>
        </div>

        <div v-if="game.helpers && playing" class="card">
          <HelperCard :helpers="game.helpers" :disabled="busy" @pick="pickAnswer" />
          <p class="hint-text" style="margin:8px 0 0">Walk to the ⭐ exit on your map and pick one.</p>
        </div>

        <div class="card view-card">
          <span class="hint-text">View</span>
          <div class="mode">
            <button class="btn ghost" :class="{ active: view === 'adventure' }" @click="setView('adventure')">Adventure</button>
            <button class="btn ghost" :class="{ active: view === 'hedge' }" @click="setView('hedge')">Hedge maze</button>
          </div>
          <p class="hint-text" style="margin:0">
            {{ view === 'hedge' ? 'W / ↑ walks forward, S / ↓ steps back, A D / ← → turn.' : 'Arrow keys or WASD move on the map.' }}
            Space punches, M opens the map, V switches view. Your progress carries over.
          </p>
        </div>

        <div v-if="error" class="alert error">{{ error }}</div>

        <div class="card log">
          <p v-if="!log.length" class="hint-text" style="margin:0">
            Collect the 🔑 keys, then reach the exit and name the secret. Step on glowing <b>?</b> crystals to ask (phantoms can't touch you there),
            grab scrolls for free clues, and punch phantoms away with Space. A hit costs a heart.
            Move with the keys, the joystick or a swipe. Press P to pause.
          </p>
          <div v-for="(l, i) in log" :key="i" class="log-line" :class="l.who">
            <b>{{ { you: user?.username || 'You', host: 'Host', scroll: 'Scroll', ghost: 'Phantom', key: 'Key' }[l.who] }}</b> {{ l.text }}
          </div>
        </div>

        <div class="card hint-card" :class="game.torch_used ? 'used' : game.torch_ready ? 'ready' : playing ? 'locked' : 'closed'">
          <div class="stat"><span>Torch</span><b>{{ game.torch_used ? 'Used' : game.torch_ready ? 'Ready!' : playing ? 'Locked' : '–' }}</b></div>
          <button v-if="game.torch_ready" class="btn warn block hint-ready" :disabled="busy" @click="sync('torch')">
            🔥 Light the whole maze (5s)
          </button>
          <button v-else class="btn locked block" disabled>
            {{ game.torch_used ? '✓ Torch used' : playing ? `🔒 Unlocks in ${movesToTorch} ${movesToTorch === 1 ? 'move' : 'moves'}` : 'Game over' }}
          </button>
        </div>
        <button class="btn ghost block" :disabled="busy" @click="newGame">{{ playing ? 'Give up & new maze' : 'New maze' }}</button>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.maze-page {
  /* wider than the normal 960px page so the maze can grow on big screens */
  --page: min(1240px, 100vw - 32px);
  width: var(--page); margin-left: calc((100% - var(--page)) / 2);
  display: grid; grid-template-columns: minmax(0, 1fr) minmax(280px, 360px); gap: 24px; align-items: start;
}
@media (max-width: 860px) {
  .maze-page { grid-template-columns: 1fr; }
}
.maze-card { padding: 10px; }
.maze-card.flash { animation: hurt 0.4s; }
@keyframes hurt { 30% { box-shadow: 0 0 0 4px var(--bad); } }

/* the 3D view */
.stage {
  position: relative; height: clamp(360px, 100vh - 150px, 820px); border-radius: 10px; overflow: hidden;
  background: #9fd0f2; touch-action: none; user-select: none; -webkit-user-select: none;
}
@media (max-width: 860px) { .stage { height: clamp(380px, 78vh, 680px); } }
/* full screen: the browser's own (Esc exits), or a window-sized fallback on phones without it */
.stage:fullscreen { height: 100vh; width: 100vw; border-radius: 0; }
.stage.pseudo-full { position: fixed; inset: 0; z-index: 1000; height: 100dvh; width: 100vw; border-radius: 0; }
/* red edges when a phantom hits you */
.stage::after {
  content: ''; position: absolute; inset: 0; pointer-events: none; z-index: 3; opacity: 0; transition: opacity 0.4s;
  box-shadow: inset 0 0 90px 20px rgba(220, 20, 50, 0.75);
}
.stage.hurt::after { opacity: 1; transition: none; }

.hud { position: absolute; inset: 0; z-index: 4; pointer-events: none; font-family: var(--font-display); --hud-pad: clamp(10px, 1.6vw, 18px); }
.hud button, .hud form, .hud input, .joystick, .interact { pointer-events: auto; }
.hud-left { position: absolute; top: var(--hud-pad); left: var(--hud-pad); display: flex; flex-direction: column; gap: 8px; align-items: flex-start; }
.hearts { display: flex; gap: 5px; }
.hearts svg { width: 30px; height: 30px; fill: #ff3b5c; stroke: #3a0010; stroke-width: 1.5; filter: drop-shadow(0 2px 4px rgba(0, 0, 0, 0.5)); transition: transform 0.3s; }
.hearts svg.lost { fill: rgba(255, 255, 255, 0.25); stroke: rgba(0, 0, 0, 0.45); filter: none; transform: scale(0.85); }
.chip {
  display: inline-flex; align-items: baseline; gap: 8px; padding: 4px 12px; border-radius: 999px;
  background: rgba(12, 14, 22, 0.62); border: 1px solid rgba(255, 255, 255, 0.18); color: #f3ead8; backdrop-filter: blur(6px);
}
.chip span { font-size: 0.66rem; letter-spacing: 0.18em; text-transform: uppercase; opacity: 0.75; }
.chip b { font-family: var(--font-mono); font-size: 1.05rem; color: #ffd27a; }
.minimap-btn {
  --mm: clamp(104px, 15vw, 172px);
  width: var(--mm); padding: 0; border: 0; background: none; cursor: pointer; display: flex; flex-direction: column; gap: 4px; align-items: stretch;
  transition: transform 0.2s;
}
.minimap-btn:hover { transform: scale(1.03); }
.minimap-btn small { text-shadow: 0 1px 3px rgba(0, 0, 0, 0.9); }
.ghost-warn {
  display: flex; align-items: center; gap: 8px; padding: 6px 10px; border-radius: 10px; width: max-content; max-width: 210px;
  background: rgba(60, 4, 14, 0.85); border: 1px solid #ff3048; color: #ffe1e5; font-family: var(--font-body); font-size: 0.78rem; line-height: 1.3;
  box-shadow: 0 0 24px rgba(255, 40, 64, 0.45); animation: warn-pulse 0.8s ease-in-out infinite; pointer-events: none;
}
.ghost-warn b { display: block; color: #ff6b7d; font-size: 0.85rem; }
.warn-icon { font-size: 1.3rem; color: #ff3048; }
@keyframes warn-pulse { 50% { box-shadow: 0 0 36px rgba(255, 40, 64, 0.8); } }
.warn-enter-active, .warn-leave-active { transition: opacity 0.2s, transform 0.2s; }
.warn-enter-from, .warn-leave-to { opacity: 0; transform: translateY(-6px); }
@media (prefers-reduced-motion: reduce) { .ghost-warn { animation: none; } }
.minimap-btn > :first-child { height: calc(var(--mm) - 12px); }
.minimap-btn small { font-family: var(--font-mono); font-size: 0.6rem; color: rgba(243, 234, 216, 0.7); text-align: center; letter-spacing: 0.08em; }
.hud-time {
  position: absolute; top: var(--hud-pad); left: 50%; transform: translateX(-50%); padding: 5px 16px; border-radius: 999px;
  font-family: var(--font-mono); font-size: 1.1rem; color: #f3ead8; background: rgba(12, 14, 22, 0.62); border: 1px solid rgba(255, 255, 255, 0.18);
  backdrop-filter: blur(6px);
}
.hud-time.low { color: #ff5a6e; border-color: #ff5a6e; animation: fade 1s ease-in-out infinite; }
@keyframes fade { 50% { opacity: 0.55; } }
.hud-right { position: absolute; top: var(--hud-pad); right: var(--hud-pad); display: flex; flex-direction: column; gap: 8px; align-items: flex-end; }
.tools { display: flex; gap: 6px; }
.tool {
  height: 38px; min-width: 38px; padding: 0 9px; border-radius: 10px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  background: rgba(12, 14, 22, 0.62); border: 1px solid rgba(255, 255, 255, 0.2); color: #f3ead8; backdrop-filter: blur(6px);
  font-family: var(--font-body); font-size: 0.82rem; font-weight: 600; transition: border-color 0.2s, background 0.2s;
}
.tool:hover:not(:disabled) { border-color: #ffd27a; background: rgba(40, 30, 10, 0.7); }
.tool:disabled { opacity: 0.5; cursor: default; }
.tool svg { width: 18px; height: 18px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.tool svg .solid { fill: currentColor; stroke: none; }
.view-switch { color: #ffd27a; border-color: rgba(255, 210, 122, 0.5); }
.keys-plaque {
  display: flex; flex-direction: column; align-items: center; padding: 4px 14px 6px;
  border-radius: 10px; border: 2px solid #c99a3b; color: #ffd27a;
  background: linear-gradient(180deg, rgba(60, 38, 10, 0.92), rgba(28, 18, 6, 0.92)); box-shadow: 0 2px 14px rgba(0, 0, 0, 0.35);
}
.keys-plaque span { font-size: 0.7rem; letter-spacing: 0.2em; text-transform: uppercase; }
.keys-plaque b { display: flex; align-items: center; gap: 6px; font-size: 1.5rem; line-height: 1.1; color: #fff1cc; }
.keys-plaque svg { width: 22px; height: 22px; fill: none; stroke: #ffcf4d; stroke-width: 2.4; stroke-linecap: round; }
.keys-plaque.done { border-color: #ffe27a; box-shadow: 0 0 22px rgba(255, 215, 110, 0.6); }

.toast {
  position: absolute; left: 50%; top: calc(var(--hud-pad) + 48px); transform: translateX(-50%); max-width: min(520px, 62%);
  padding: 8px 14px; border-radius: 10px; font-family: var(--font-body); font-size: 0.92rem; color: #f3ead8; text-align: center;
  background: rgba(12, 14, 22, 0.78); border: 1px solid rgba(255, 255, 255, 0.18); backdrop-filter: blur(6px);
}
.toast b { margin-right: 4px; color: #ffd27a; }
.toast.ghost b { color: #ff5a6e; }
.toast.scroll b { color: #8fd3ff; }
.toast-enter-active, .toast-leave-active { transition: opacity 0.25s, transform 0.25s; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translate(-50%, -8px); }

.interact {
  position: absolute; left: 50%; bottom: calc(var(--hud-pad) + 8px); transform: translateX(-50%); width: min(440px, calc(100% - 330px));
  padding: 12px 14px; border-radius: 12px; display: flex; flex-direction: column; gap: 8px; font-family: var(--font-body);
  background: rgba(12, 14, 22, 0.85); border: 2px solid var(--warn); color: #f3ead8; backdrop-filter: blur(8px);
}
.interact.vault { border-color: #ffcf4d; }
.interact b { font-size: 0.95rem; }
.interact p { margin: 0; font-size: 0.78rem; color: rgba(243, 234, 216, 0.7); }
.interact .composer { margin: 0; }
.interact-error { font-size: 0.8rem; color: #ff8a9a; }

.joystick {
  position: absolute; left: calc(var(--hud-pad) + 6px); bottom: calc(var(--hud-pad) + 6px); width: 124px; height: 124px; border-radius: 50%;
  display: grid; place-items: center; touch-action: none; cursor: grab;
}
.joystick .ring {
  position: absolute; inset: 0; border-radius: 50%; background: radial-gradient(circle, rgba(12, 14, 22, 0.35), rgba(12, 14, 22, 0.6));
  border: 2px solid rgba(255, 255, 255, 0.35); backdrop-filter: blur(4px);
}
.joystick .arrow { position: absolute; width: 0; height: 0; border: 7px solid transparent; opacity: 0.7; }
.joystick .arrow.up { top: 8px; border-bottom-color: #fff; }
.joystick .arrow.down { bottom: 8px; border-top-color: #fff; }
.joystick .arrow.left { left: 8px; border-right-color: #fff; }
.joystick .arrow.right { right: 8px; border-left-color: #fff; }
.joystick .knob {
  width: 52px; height: 52px; border-radius: 50%; position: relative; z-index: 1;
  background: radial-gradient(circle at 35% 30%, #fff6d8, #ffcf4d 45%, #c9871c);
  border: 2px solid rgba(58, 36, 5, 0.6); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.45); transition: transform 0.12s;
}
.joystick.active { cursor: grabbing; }
.joystick.active .knob { transition: none; }

.actions { position: absolute; right: calc(var(--hud-pad) + 4px); bottom: calc(var(--hud-pad) + 4px); display: flex; align-items: flex-end; gap: 12px; }
.action {
  border-radius: 50%; cursor: pointer; display: grid; place-items: center; padding: 0; position: relative;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45); transition: transform 0.1s, filter 0.2s;
}
.action:active:not(:disabled) { transform: scale(0.92); }
.action:disabled { cursor: default; filter: saturate(0.35) brightness(0.8); }
.action small { position: absolute; bottom: 7px; font-family: var(--font-mono); font-size: 0.55rem; letter-spacing: 0.06em; }
.torch { width: 54px; height: 54px; background: radial-gradient(circle at 35% 30%, #ffb27a, #e2531f); border: 3px solid #ffd0a8; color: #fff3e0; margin-bottom: 6px; }
.torch svg { width: 24px; height: 24px; fill: none; stroke: #fff3e0; stroke-width: 1.6; margin-top: -8px; }
.torch svg .solid { fill: #fff3e0; stroke: none; }
.punch.denied { animation: nope 0.3s ease-in-out; }
@keyframes nope { 25% { transform: translateX(-5px); } 75% { transform: translateX(5px); } }
.punch {
  width: 78px; height: 78px; border: 3px solid #ffd27a; color: #3a2405;
  /* the gold fills up clockwise while the punch recharges */
  background:
    radial-gradient(circle, #ffd76e 0 52%, transparent 53%),
    conic-gradient(#ffb02e calc(var(--charge) * 360deg), rgba(0, 0, 0, 0.6) 0);
}
.punch svg { width: 34px; height: 34px; fill: #ffe6a3; stroke: #3a2405; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; margin-top: -6px; }

.map-overlay {
  position: absolute; inset: 0; z-index: 6; display: grid; place-items: center; padding: 16px;
  background: rgba(5, 6, 10, 0.72); backdrop-filter: blur(6px);
}
.map-panel {
  display: flex; flex-direction: column; gap: 10px; padding: 14px; border-radius: 14px; max-height: 100%;
  background: rgba(16, 18, 26, 0.92); border: 1px solid rgba(255, 210, 122, 0.4); color: #f3ead8;
}
.map-panel header { display: flex; justify-content: space-between; align-items: center; }
.map-big { width: min(70vh, 78vw, 640px); height: min(70vh, 78vw, 640px); }
.stage.is-full .map-big { width: min(78vh, 84vw); height: min(78vh, 84vw); }
.legend { display: flex; flex-wrap: wrap; gap: 6px 14px; margin: 0; padding: 0; list-style: none; font-family: var(--font-body); font-size: 0.78rem; max-width: min(70vh, 78vw, 640px); }
.legend li { display: flex; align-items: center; gap: 6px; }
.lg { width: 12px; height: 12px; display: inline-block; border-radius: 3px; }
.lg.you { background: #ff7a1a; clip-path: polygon(0 0, 100% 50%, 0 100%, 30% 50%); }
.lg.start { background: #2fd38a; }
.lg.exit { background: #ffcf4d; clip-path: polygon(50% 0, 61% 35%, 98% 35%, 68% 57%, 79% 91%, 50% 70%, 21% 91%, 32% 57%, 2% 35%, 39% 35%); }
.lg.key { background: #ffcf4d; border-radius: 50%; }
.lg.crystal { background: #ffb347; clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%); }
.lg.scroll { background: #8fd3ff; height: 7px; }
.lg.phantom { background: #ff3048; border-radius: 50%; }
.lg.fog { background: #11140f; border: 1px solid rgba(255, 255, 255, 0.3); }

.view-pick { display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; margin-top: 4px; }
.view-pick button {
  display: flex; flex-direction: column; gap: 2px; padding: 10px 14px; min-width: 170px; border-radius: 10px; cursor: pointer; text-align: left;
  background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.2); color: #f3ead8; font-family: var(--font-body);
}
.view-pick button.on { border-color: #ffd27a; background: rgba(255, 210, 122, 0.12); }
.view-pick small { color: rgba(243, 234, 216, 0.6); font-size: 0.74rem; }
.view-card { display: flex; flex-direction: column; gap: 8px; padding: 14px; }
.view-card .mode { margin: 0; }

@media (max-width: 860px), (max-height: 560px) {
  .hearts svg { width: 24px; height: 24px; }
  .tool span { display: none; }
  .keys-plaque { padding: 2px 10px 4px; }
  .keys-plaque b { font-size: 1.2rem; }
  .joystick { width: 112px; height: 112px; }
  .punch { width: 74px; height: 74px; }
  /* on a phone the ask panel sits above the joystick and buttons */
  .interact { width: calc(100% - 2 * var(--hud-pad)); bottom: calc(var(--hud-pad) + 132px); }
  .toast { max-width: 70%; top: calc(var(--hud-pad) + 44px); font-size: 0.82rem; }
}

.level-badge { text-transform: capitalize; }
.level-badge.easy { color: var(--good); }
.level-badge.medium { color: var(--gold); }
.level-badge.hard { color: var(--bad); }
.pick-row { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.fs-help {
  pointer-events: auto; width: 220px; padding: 8px 12px 10px; border-radius: 12px; font-family: var(--font-body);
  background: rgba(14, 12, 20, 0.78); border: 1px solid rgba(79, 209, 161, 0.55); color: #f3ead8; backdrop-filter: blur(6px);
}
.fs-help:not(.open) { width: auto; padding: 6px 12px; }
.fs-help-head { all: unset; cursor: pointer; display: flex; justify-content: space-between; gap: 10px; width: 100%;
  font-weight: 700; font-size: 0.85rem; color: #4fd1a1; }
.fs-help-facts { margin-top: 6px; font-size: 0.82rem; }
.fs-help-facts b { color: #ffcf4d; font-family: var(--font-mono); }
.fs-help small { display: block; margin-top: 8px; font-size: 0.72rem; color: rgba(243, 234, 216, 0.7); }
.fs-log-lines { margin-top: 6px; display: flex; flex-direction: column; gap: 4px; font-size: 0.8rem; line-height: 1.35;
  max-height: 34vh; overflow-y: auto; }
.fs-log-empty { color: rgba(243, 234, 216, 0.6); font-size: 0.75rem; }
.fs-log .log-line.host b { color: #c9a7ff; }
.fs-log .log-line.you b { color: #4fd1a1; }
.pick-chip.chosen { background: rgba(79, 209, 161, 0.45); border-color: #4fd1a1; }
.pick-chip { padding: 4px 10px; border-radius: 999px; border: 1px solid rgba(79, 209, 161, 0.6); background: rgba(79, 209, 161, 0.15);
  color: #f3ead8; font: inherit; font-size: 0.82rem; text-transform: capitalize; cursor: pointer; }
.pick-chip:hover:not(:disabled) { background: rgba(79, 209, 161, 0.3); }
/* covers the whole maze while paused, so pausing can't be used to study the map */
.veil {
  position: absolute; inset: 0; z-index: 5; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 10px; padding: 24px; text-align: center;
  background: radial-gradient(ellipse at center, rgba(10, 9, 14, 0.82), rgba(5, 5, 8, 0.96));
  backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
}
.veil h2 { margin: 0; font-family: var(--font-display); font-size: clamp(1.3rem, 3vw, 2rem); color: #f3ead8; }
.veil p { margin: 0; color: rgba(243, 234, 216, 0.7); max-width: 32ch; }
.veil small { color: rgba(243, 234, 216, 0.45); font-size: 0.78rem; letter-spacing: 0.08em; }
.start-btn { margin-top: 8px; padding: 14px 34px; font-size: 1.05rem; display: inline-flex; align-items: center; gap: 10px; box-shadow: 0 0 0 0 rgba(217, 181, 110, 0.5); animation: beckon 2.2s ease-out infinite; }
.start-btn svg, .clock-btn svg { width: 18px; height: 18px; fill: currentColor; }
@keyframes beckon { 0% { box-shadow: 0 0 0 0 rgba(217, 181, 110, 0.45); } 70%, 100% { box-shadow: 0 0 0 16px rgba(217, 181, 110, 0); } }
.veil-enter-active, .veil-leave-active { transition: opacity 0.25s; }
.veil-enter-from, .veil-leave-to { opacity: 0; }
.clock-btn { display: flex; align-items: center; justify-content: center; gap: 10px; }
.clock-btn:not(.running) { border-color: var(--gold); color: var(--gold); }
.clock-btn kbd { font-family: var(--font-mono); font-size: 0.7rem; padding: 1px 6px; border: 1px solid var(--line-strong); border-radius: 4px; opacity: 0.7; }
@keyframes pulse { 50% { transform: scale(0.85); } }
.side { display: flex; flex-direction: column; gap: 14px; }
.stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; padding: 14px; }
.stats div { display: flex; flex-direction: column; gap: 2px; }
.stats span { color: var(--muted); font-size: 0.8rem; }
.stats b { font-size: 1.3rem; }
.stats b.low { color: var(--bad); animation: pulse 1s ease-in-out infinite; }
.log { padding: 14px; display: flex; flex-direction: column; gap: 6px; font-size: 0.92rem; }
.log-line b { margin-right: 4px; }
.log-line.host b { color: var(--brand-2); }
.log-line.scroll b { color: #4cc9f0; }
.log-line.ghost b { color: var(--bad); }
.log-line.key b { color: #ffcf4d; }
.log-line.you b { color: var(--good); }
@media (prefers-reduced-motion: reduce) { .stats b.low, .start-btn, .hud-time.low { animation: none; } }
</style>
