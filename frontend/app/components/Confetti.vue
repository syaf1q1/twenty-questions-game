<script setup lang="ts">
// Full-screen confetti burst, played once each time `fire` changes to a new value.
const props = defineProps<{ fire: number }>()
const canvas = ref<HTMLCanvasElement | null>(null)
let frame = 0

const COLORS = ['#6d5dfc', '#8f7dff', '#2fd38a', '#ffc857', '#ff6b81', '#4cc9f0']

function burst() {
  const el = canvas.value
  if (!el) return
  const ctx = el.getContext('2d')!
  el.width = window.innerWidth
  el.height = window.innerHeight
  const pieces = Array.from({ length: 220 }, (_, i) => {
    const fromLeft = i % 2 === 0
    return {
      x: fromLeft ? 0 : el.width,
      y: el.height * 0.75,
      vx: (fromLeft ? 1 : -1) * (6 + Math.random() * 10),
      vy: -(12 + Math.random() * 14),
      size: 6 + Math.random() * 8,
      rot: Math.random() * Math.PI,
      spin: (Math.random() - 0.5) * 0.4,
      color: COLORS[i % COLORS.length],
      round: Math.random() < 0.3,
    }
  })
  const started = performance.now()
  cancelAnimationFrame(frame)
  const tick = (t: number) => {
    const age = t - started
    ctx.clearRect(0, 0, el.width, el.height)
    ctx.globalAlpha = Math.max(0, 1 - Math.max(0, age - 3000) / 1200)
    for (const p of pieces) {
      p.vy += 0.35
      p.vx *= 0.99
      p.x += p.vx
      p.y += p.vy
      p.rot += p.spin
      ctx.save()
      ctx.translate(p.x, p.y)
      ctx.rotate(p.rot)
      ctx.fillStyle = p.color!
      if (p.round) {
        ctx.beginPath(); ctx.arc(0, 0, p.size / 2, 0, Math.PI * 2); ctx.fill()
      } else {
        ctx.fillRect(-p.size / 2, -p.size / 4, p.size, p.size / 2)
      }
      ctx.restore()
    }
    if (age < 4200) frame = requestAnimationFrame(tick)
    else ctx.clearRect(0, 0, el.width, el.height)
  }
  frame = requestAnimationFrame(tick)
}

watch(() => props.fire, (n) => { if (n) burst() })
onBeforeUnmount(() => cancelAnimationFrame(frame))
</script>

<template>
  <canvas ref="canvas" class="confetti" aria-hidden="true" />
</template>

<style scoped>
.confetti { position: fixed; inset: 0; pointer-events: none; z-index: 50; }
</style>
