<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

interface Line { who: 'you' | 'host'; text: string }
interface Game {
  id: string; category: string; history: Line[]; used: number; max: number; hint_after: number
  status: 'playing' | 'won' | 'lost'; hinted: boolean; hint_ready: boolean; answer: string | null; score: number
  paused: boolean; started: boolean; seconds: number
  difficulty: Level; hints_used: number; hints_total: number; helpers: Helpers | null
}
import type { Level } from '~/components/LevelPicker.vue'
import type { Helpers } from '~/components/HelperCard.vue'

const LEVEL_NOTES: Record<Level, string> = {
  easy: '30 moves · 3 hints · answer list',
  medium: '20 moves · 1 hint',
  hard: '15 moves · no hints · ×1.5 points',
}
// the chosen level is remembered for next time
const level = ref<Level>('medium')

const { api, user } = useAuth()
const { play: sound } = useSound()
const game = ref<Game | null>(null)
const mode = ref<'ask' | 'guess'>('ask')
const text = ref('')
const busy = ref(false)
const loading = ref(true)
const error = ref('')
const confetti = ref(0)
const celebrate = useState<boolean>('tq_celebrate', () => false) // background "?" turn into stars
let celebrateTimer: ReturnType<typeof setTimeout> | undefined
function celebrateWin() {
  confetti.value++
  celebrate.value = true
  clearTimeout(celebrateTimer)
  celebrateTimer = setTimeout(() => (celebrate.value = false), 5000)
}
onBeforeUnmount(() => { clearTimeout(celebrateTimer); celebrate.value = false })
const shake = ref(false)
const chat = ref<HTMLElement | null>(null)

const left = computed(() => (game.value ? game.value.max - game.value.used : 0))
const playing = computed(() => game.value?.status === 'playing')
const paused = computed(() => playing.value && !!game.value?.paused)
const live = computed(() => playing.value && !paused.value)

// stopwatch: the server says how many seconds are on it; we count up locally between requests
const seconds = ref(0)
let clockBase = 0
let clockTimer: ReturnType<typeof setInterval> | undefined
const clockText = computed(() => {
  const s = Math.floor(seconds.value)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
})
watch(game, g => {
  if (!g) return
  clockBase = Date.now() - g.seconds * 1000
  seconds.value = g.seconds
})
function tickClock() {
  if (live.value) seconds.value = (Date.now() - clockBase) / 1000
}

/** Start, pause or resume. */
async function toggle() {
  if (!game.value || !playing.value || busy.value) return
  const starting = paused.value
  sound(starting ? 'send' : 'click')
  busy.value = true
  try {
    game.value = await api<Game>(`/games/${game.value.id}/turn`, { method: 'POST', body: { action: starting ? 'start' : 'pause', text: null } })
    error.value = ''
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
  // the input is disabled until busy clears, so focus it afterwards
  if (starting && live.value) { await nextTick(); input.value?.focus() }
}

/** Leaving the tab or the page pauses the game, so the stopwatch doesn't run while you're away. */
function autoPause() {
  if (live.value && !busy.value && game.value)
    api(`/games/${game.value.id}/turn`, { method: 'POST', body: { action: 'pause', text: null } }).catch(() => {})
}
async function onVisibility() {
  if (!document.hidden || !live.value || busy.value || !game.value) return
  busy.value = true
  try {
    game.value = await api<Game>(`/games/${game.value.id}/turn`, { method: 'POST', body: { action: 'pause', text: null } })
  } catch { /* try again next time */ } finally { busy.value = false }
}
function onKey(e: KeyboardEvent) {
  const t = e.target as HTMLElement
  if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA')) {
    if (e.key === 'Escape' && live.value) { e.preventDefault(); toggle() } // Esc pauses even while typing
    return
  }
  if (e.key === 'p' || e.key === 'P' || (e.key === ' ' && paused.value)) { e.preventDefault(); toggle() }
}
const input = ref<HTMLInputElement | null>(null)
onMounted(() => {
  clockTimer = setInterval(tickClock, 250)
  window.addEventListener('keydown', onKey)
  document.addEventListener('visibilitychange', onVisibility)
})
onBeforeUnmount(() => {
  clearInterval(clockTimer)
  window.removeEventListener('keydown', onKey)
  document.removeEventListener('visibilitychange', onVisibility)
  autoPause()
})
const movesToHint = computed(() => (game.value ? Math.max(0, game.value.hint_after - game.value.used) : 0))
const hintsLeft = computed(() => (game.value ? game.value.hints_total - game.value.hints_used : 0))
const hintState = computed<'locked' | 'ready' | 'used' | 'closed' | 'none'>(() => {
  if (game.value && !game.value.hints_total) return 'none'
  if (game.value && hintsLeft.value <= 0) return 'used'
  if (!playing.value) return 'closed'
  if (game.value?.hint_ready) return 'ready'
  return 'locked'
})

function answerClass(t: string) {
  const v = t.toLowerCase()
  if (v === 'yes') return 'answer-yes'
  if (v === 'no') return 'answer-no'
  if (['sometimes', 'unsure'].includes(v)) return 'answer-other'
  return ''
}

/** Yes rises, no falls, sometimes/unsure wavers. */
function answerSound(t: string) {
  const v = t.toLowerCase()
  sound(v === 'yes' ? 'yes' : v === 'no' ? 'no' : 'maybe')
}

async function scrollDown() {
  await nextTick()
  chat.value?.scrollTo({ top: chat.value.scrollHeight, behavior: 'smooth' })
}

async function load() {
  loading.value = true
  try {
    const res = await api<{ game: Game | null }>('/games/current')
    const saved = localStorage.getItem('tq_level') as Level | null
    if (saved && saved in LEVEL_NOTES) level.value = saved
    game.value = res.game ?? await api<Game>('/games', { method: 'POST', body: { difficulty: level.value } })
    if (res.game) level.value = res.game.difficulty
    scrollDown()
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    loading.value = false
  }
}

async function newGame() {
  error.value = ''
  sound('click')
  busy.value = true
  try {
    game.value = await api<Game>('/games', { method: 'POST', body: { difficulty: level.value } })
    mode.value = 'ask'
    text.value = ''
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}

/** Picking a level on the Start cover swaps the unstarted game for one at that level. */
async function setLevel(l: Level) {
  if (busy.value || l === level.value) return
  level.value = l
  localStorage.setItem('tq_level', l)
  if (game.value && playing.value && !game.value.started) await newGame()
}

/** Easy mode: clicking a possible answer gets a guess ready. */
function pickAnswer(name: string) {
  mode.value = 'guess'
  text.value = name
  input.value?.focus()
}

async function send(action: 'ask' | 'guess' | 'hint') {
  if (!game.value || busy.value) return
  error.value = ''
  const value = text.value.trim()
  if (action !== 'hint' && value.length < 2) {
    error.value = 'Type at least 2 characters.'
    return
  }
  busy.value = true
  // show the player's line straight away while the host thinks
  const pending = action === 'hint' ? null : { who: 'you' as const, text: action === 'guess' ? `Is it ${value}?` : value }
  if (pending) game.value.history.push(pending)
  sound('send')
  scrollDown()
  try {
    const next = await api<Game>(`/games/${game.value.id}/turn`, {
      method: 'POST', body: { action, text: action === 'hint' ? null : value },
    })
    game.value = next
    text.value = ''
    if (next.status === 'won') { celebrateWin(); sound('win') }
    else if (next.status === 'lost') sound('lose')
    else if (action === 'hint') sound('hint')
    else if (action === 'guess') { shake.value = true; setTimeout(() => (shake.value = false), 450); sound('wrong') }
    else answerSound(next.history[next.history.length - 1]?.text ?? '')
  } catch (err) {
    if (pending) game.value.history.pop()
    error.value = errorMessage(err)
  } finally {
    busy.value = false
    scrollDown()
  }
}

onMounted(load)
</script>

<template>
  <div>
    <Confetti :fire="confetti" />
    <div v-if="loading" class="card">Loading your game…</div>
    <div v-else-if="!game" class="card">
      <p>Could not load a game.</p>
      <div v-if="error" class="alert error">{{ error }}</div>
      <button class="btn" @click="load">Try again</button>
    </div>
    <div v-else class="game">
      <section>
        <div v-if="game.status === 'won'" class="result won">
          <h2>🎉 You got it!</h2>
          <div class="big">{{ game.answer }}</div>
          <p>Solved in {{ game.used }} {{ game.used === 1 ? 'move' : 'moves' }} · {{ clockText }} · <b>+{{ game.score }} points</b></p>
          <button class="btn good" :disabled="busy" @click="newGame">Play again</button>
        </div>
        <div v-else-if="game.status === 'lost'" class="result lost">
          <h2>Out of questions</h2>
          <p>The answer was <b style="text-transform:capitalize">{{ game.answer }}</b>.</p>
          <button class="btn" :disabled="busy" @click="newGame">Try another</button>
        </div>

        <div class="card case-card" :class="{ shake }">
          <Transition name="veil">
            <div v-if="paused" class="veil">
              <span class="eyebrow">{{ game.started ? 'Paused' : 'A new case' }}</span>
              <h2>{{ game.started ? 'The host waits.' : 'Ready when you are.' }}</h2>
              <p v-if="!game.started">I'm thinking of {{ /^[aeiou]/.test(game.category) ? 'an' : 'a' }} <b>{{ game.category }}</b>. The clock starts when you do.</p>
              <LevelPicker v-if="!game.started" dark :model-value="level" :notes="LEVEL_NOTES" :disabled="busy" @update:model-value="setLevel" />
              <p v-else>{{ clockText }} on the clock · {{ left }} {{ left === 1 ? 'move' : 'moves' }} left</p>
              <button class="btn start-btn" :disabled="busy" @click="toggle">
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg>
                {{ game.started ? 'Resume' : 'Start' }}
              </button>
              <small>or press Space</small>
            </div>
          </Transition>
          <div ref="chat" class="chat">
            <p v-if="!game.history.length" class="empty">
              I'm thinking of {{ /^[aeiou]/.test(game.category) ? 'an' : 'a' }} <b>{{ game.category }}</b>.<br>
              Ask me a yes/no question to begin!
            </p>
            <div v-for="(line, i) in game.history" :key="i" class="bubble-row" :class="line.who">
              <PixelAvatar :id="line.who === 'you' ? user?.avatar : 'host'" :size="30" />
              <div class="bubble" :class="line.who">
                <div class="who">{{ line.who === 'you' ? user?.username || 'You' : 'Host' }}</div>
                <span :class="line.who === 'host' ? answerClass(line.text) : ''">{{ line.text }}</span>
              </div>
            </div>
            <div v-if="busy && playing" class="typing">Host is thinking…</div>
          </div>

          <template v-if="playing">
            <HelperCard v-if="game.helpers" class="helper-box" :helpers="game.helpers" :disabled="busy || paused" @pick="pickAnswer" />
            <div class="mode">
              <button class="btn ghost" :class="{ active: mode === 'ask' }" @click="mode = 'ask'">Ask a question</button>
              <button class="btn ghost" :class="{ active: mode === 'guess' }" @click="mode = 'guess'">Make a guess</button>
            </div>
            <form class="composer" @submit.prevent="send(mode)">
              <input
                ref="input" v-model="text" maxlength="200" :disabled="busy || paused" autocomplete="off"
                :placeholder="mode === 'ask' ? 'e.g. Is it bigger than a car?' : 'e.g. penguin'"
              >
              <button class="btn" :disabled="busy || paused">{{ mode === 'ask' ? 'Ask' : 'Guess' }}</button>
            </form>
            <p class="hint-text">Ask yes/no questions only. Need a hint? Use the <b>Hint</b> button on the right; typing "hint" here uses up a move.</p>
          </template>
          <div v-if="error" class="alert error">{{ error }}</div>
        </div>
      </section>

      <aside class="side">
        <button v-if="playing" class="btn ghost block clock-btn" :class="{ running: live }" :disabled="busy" @click="toggle">
          <svg v-if="live" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z" /></svg>
          <svg v-else viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" /></svg>
          {{ live ? 'Pause' : game.started ? 'Resume' : 'Start' }}
          <kbd>P</kbd>
        </button>
        <div class="card">
          <div class="stat"><span class="hint-text">Category</span><span class="level-badge" :class="game.difficulty">{{ game.difficulty }}</span></div>
          <div class="category">{{ game.category }}</div>
        </div>
        <div class="card">
          <div class="stat"><span>Moves used</span><b>{{ game.used }} / {{ game.max }}</b></div>
          <div class="meter"><div :style="{ width: `${(game.used / game.max) * 100}%` }" /></div>
          <div class="stat" style="margin-top:12px"><span>Left</span><b>{{ left }}</b></div>
          <div class="stat"><span>Time</span><b class="clock" :class="{ frozen: paused }">{{ clockText }}</b></div>
          <div class="hint-text">Questions, guesses and hints each use one move.</div>
        </div>
        <div class="card hint-card" :class="hintState">
          <div class="stat"><span>{{ game.hints_total > 1 ? `Hints ${game.hints_used}/${game.hints_total}` : 'Hint' }}</span>
            <b>{{ { used: 'Used', ready: 'Ready!', locked: 'Locked', closed: 'Not used', none: 'None on hard' }[hintState] }}</b>
          </div>
          <template v-if="hintState === 'locked'">
            <div class="hint-progress">
              <div class="hint-dots" :title="`${game.used} of ${game.hint_after} moves`">
                <span v-for="n in game.hint_after" :key="n" :class="{ on: n <= game.used }" />
              </div>
              <span class="hint-count">{{ game.used }} / {{ game.hint_after }} moves</span>
            </div>
            <button class="btn locked block" disabled>
              🔒 Unlocks in {{ movesToHint }} {{ movesToHint === 1 ? 'move' : 'moves' }}
            </button>
          </template>
          <button v-else-if="hintState === 'ready'" class="btn warn block hint-ready" :disabled="busy || paused" @click="send('hint')">
            💡 {{ game.hints_total > 1 ? `Use a hint (${hintsLeft} left)` : 'Use my hint' }}
          </button>
          <button v-else class="btn locked block" disabled>
            {{ hintState === 'used' ? (game.hints_total > 1 ? '✓ All hints used' : '✓ Hint used') : hintState === 'none' ? '🔥 No hints on hard' : 'Game over' }}
          </button>
        </div>
        <button class="btn ghost block" :disabled="busy" @click="newGame">
          {{ playing ? 'Give up & start new' : 'New game' }}
        </button>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.case-card { position: relative; overflow: hidden; }
/* covers the conversation while paused */
.veil {
  position: absolute; inset: 0; z-index: 5; display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 10px; padding: 24px; text-align: center; border-radius: inherit;
  background: radial-gradient(ellipse at center, rgba(10, 9, 14, 0.82), rgba(5, 5, 8, 0.96));
  backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
}
.veil h2 { margin: 0; font-family: var(--font-display); font-size: clamp(1.3rem, 3vw, 2rem); color: #f3ead8; }
.veil p { margin: 0; color: rgba(243, 234, 216, 0.7); max-width: 36ch; }
.veil p b { color: var(--gold); text-transform: capitalize; }
.veil small { color: rgba(243, 234, 216, 0.45); font-size: 0.78rem; letter-spacing: 0.08em; }
.start-btn { margin-top: 8px; padding: 14px 34px; font-size: 1.05rem; display: inline-flex; align-items: center; gap: 10px; animation: beckon 2.2s ease-out infinite; }
.start-btn svg, .clock-btn svg { width: 18px; height: 18px; fill: currentColor; }
@keyframes beckon { 0% { box-shadow: 0 0 0 0 rgba(217, 181, 110, 0.45); } 70%, 100% { box-shadow: 0 0 0 16px rgba(217, 181, 110, 0); } }
.veil-enter-active, .veil-leave-active { transition: opacity 0.25s; }
.veil-enter-from, .veil-leave-to { opacity: 0; }
.clock-btn { display: flex; align-items: center; justify-content: center; gap: 10px; }
.clock-btn:not(.running) { border-color: var(--gold); color: var(--gold); }
.clock-btn kbd { font-family: var(--font-mono); font-size: 0.7rem; padding: 1px 6px; border: 1px solid var(--line-strong); border-radius: 4px; opacity: 0.7; }
.helper-box { margin: 4px 0 12px; padding: 12px 14px; border: 1px dashed color-mix(in srgb, var(--good) 45%, transparent); border-radius: 12px; }
.level-badge { font-size: 0.7rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; padding: 2px 8px; border-radius: 999px; border: 1px solid; }
.level-badge.easy { color: var(--good); }
.level-badge.medium { color: var(--gold); }
.level-badge.hard { color: var(--bad); }
.clock { font-family: var(--font-mono); font-variant-numeric: tabular-nums; }
.clock.frozen { color: var(--muted); }
@media (prefers-reduced-motion: reduce) { .start-btn { animation: none; } }
</style>
