<script setup lang="ts">
// Animated page background: a slowly drifting colour glow (aurora) with faint "?" marks
// floating upwards. On the Play page it is calmer so the chat stays easy to read.
// When a game is won, the "?" marks turn into gold stars and ticks for a few seconds.
const route = useRoute()
const celebrate = useState<boolean>('tq_celebrate', () => false)
const calm = computed(() => route.path === '/play' || route.path === '/maze')

const COUNT = 18
const CALM_COUNT = 8

// fixed random layout (seeded) so the marks don't jump around between pages
let seed = 7
const rand = () => ((seed = (seed * 9301 + 49297) % 233280) / 233280)
const marks = Array.from({ length: COUNT }, (_, i) => ({
  i,
  left: `${Math.round(rand() * 96 + 2)}%`,
  size: `${Math.round(18 + rand() * 46)}px`,
  duration: `${Math.round(22 + rand() * 20)}s`,
  delay: `${-Math.round(rand() * 40)}s`, // negative = already mid-flight on page load
  sway: `${Math.round(4 + rand() * 5)}s`,
  spin: `${Math.round(rand() * 50 - 25)}deg`,
  y: `${Math.round(rand() * 90)}vh`, // resting spot when motion is reduced
  alpha: (0.05 + rand() * 0.09).toFixed(3),
}))

const glyph = (i: number) => (celebrate.value ? (i % 3 === 0 ? '✓' : '★') : '?')
</script>

<template>
  <div class="bg" :class="{ calm, celebrate }" aria-hidden="true">
    <div class="aurora a1" />
    <div class="aurora a2" />
    <div class="aurora a3" />
    <div class="fog f1" />
    <div class="fog f2" />
    <span
      v-for="m in marks" v-show="!calm || celebrate || m.i < CALM_COUNT" :key="m.i" class="mark"
      :style="{ left: m.left, fontSize: m.size, animationDuration: m.duration, animationDelay: m.delay,
                '--spin': m.spin, '--y': m.y, '--alpha': m.alpha }"
    >
      <span class="sway" :style="{ animationDuration: m.sway }">
        <span class="glyph">{{ glyph(m.i) }}</span>
      </span>
    </span>
    <div class="vignette" />
    <div class="grain" />
  </div>
</template>

<style scoped>
.bg { position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none; }

/* ---- aurora: three big blurred colour blobs drifting slowly ---- */
.aurora { position: absolute; border-radius: 50%; filter: blur(90px); opacity: var(--aurora-opacity); transition: background 0.6s; will-change: transform; }
.a1 { width: 60vw; height: 60vw; left: -15vw; top: -25vw; background: var(--aurora-1); animation: drift1 26s ease-in-out infinite alternate; }
.a2 { width: 50vw; height: 50vw; right: -15vw; top: -10vw; background: var(--aurora-2); animation: drift2 32s ease-in-out infinite alternate; }
.a3 { width: 45vw; height: 45vw; left: 25vw; bottom: -30vw; background: var(--aurora-3); animation: drift3 38s ease-in-out infinite alternate; opacity: calc(var(--aurora-opacity) * 0.75); }
@keyframes drift1 { to { transform: translate(18vw, 14vh) scale(1.15); } }
@keyframes drift2 { to { transform: translate(-20vw, 22vh) scale(0.9); } }
@keyframes drift3 { to { transform: translate(-12vw, -18vh) scale(1.2); } }

/* ---- floating question marks ---- */
.mark {
  position: absolute; top: 0; font-family: var(--font-display); font-style: italic; font-weight: 500; line-height: 1;
  color: var(--mark-color); filter: blur(0.6px);
  opacity: var(--alpha); animation-name: rise; animation-timing-function: linear; animation-iteration-count: infinite;
  transition: opacity 0.6s, color 0.6s;
}
.sway { display: inline-block; animation: sway ease-in-out infinite alternate; }
.glyph { display: inline-block; transition: transform 0.35s cubic-bezier(.2, 1.6, .4, 1); }
@keyframes rise {
  from { transform: translateY(110vh) rotate(0deg); }
  to { transform: translateY(-15vh) rotate(var(--spin)); }
}
@keyframes sway { from { transform: translateX(-14px); } to { transform: translateX(14px); } }

/* ---- low fog drifting sideways ---- */
.fog {
  position: absolute; left: -50%; width: 200%; height: 45vh; opacity: 0.5; filter: blur(40px);
  background: radial-gradient(ellipse at 30% 50%, rgba(140, 120, 200, 0.10), transparent 60%),
              radial-gradient(ellipse at 70% 60%, rgba(120, 160, 190, 0.08), transparent 55%);
  will-change: transform;
}
.f1 { bottom: -8vh; animation: fog 60s linear infinite alternate; }
.f2 { top: 20vh; opacity: 0.35; animation: fog 80s linear infinite alternate-reverse; }
@keyframes fog { from { transform: translateX(-12%); } to { transform: translateX(12%); } }

/* ---- dark edges + film grain for atmosphere ---- */
.vignette { position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 40%, transparent 45%, rgba(0, 0, 0, 0.55) 100%); }
:root[data-theme='light'] .vignette { background: radial-gradient(ellipse at 50% 40%, transparent 50%, rgba(80, 60, 20, 0.12) 100%); }
.grain {
  position: absolute; inset: -50%; opacity: var(--grain-opacity); mix-blend-mode: overlay;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  animation: grain 1.2s steps(4) infinite;
}
@keyframes grain { 25% { transform: translate(-3%, 2%); } 50% { transform: translate(2%, -3%); } 75% { transform: translate(-2%, -1%); } }

/* calmer during a game: fewer marks (see v-show), fainter, softer glow */
.calm .mark { opacity: calc(var(--alpha) * 0.6); }
.calm .aurora { opacity: calc(var(--aurora-opacity) * 0.65); }

/* win: marks become gold stars/ticks and pop */
.celebrate .mark, .calm.celebrate .mark { color: var(--warn); opacity: 0.6; }
.celebrate .glyph { animation: pop 0.5s cubic-bezier(.2, 1.6, .4, 1); }
.celebrate .aurora.a3 { background: var(--aurora-win); }
@keyframes pop { from { transform: scale(0.2) rotate(-40deg); } }

/* respect the OS "reduce motion" setting: everything stays still */
@media (prefers-reduced-motion: reduce) {
  .aurora, .mark, .sway, .glyph, .fog, .grain { animation: none !important; }
  .mark { transform: translateY(var(--y)) rotate(var(--spin)); }
}
</style>
