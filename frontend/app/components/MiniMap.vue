<script setup lang="ts">
// Map of the real maze (the same grid the server generated), drawn on a canvas.
// Fog of war: cells you have not explored stay dark. Items and the exit show once discovered
// (the server only sends items you have seen), or everything while the torch burns / after the game.
//
// `radar` turns it into the round HUD radar: centred on you, showing only the explored maze, the exit
// (pinned to the rim when it's off the radar) and nearby phantoms, which it picks up even through the fog.
// `danger` (0..1) turns the rim red when a phantom is close.
interface Ghost { x: number; y: number; stunUntil?: number }
const props = defineProps<{
  grid: string[]
  size: number
  pos: [number, number]
  heading: number
  start: [number, number]
  seen: Set<string>
  items: Record<string, string>
  ghosts: Ghost[]
  sight: number
  reveal: boolean
  theme: 'adventure' | 'hedge'
  large?: boolean
  radar?: boolean
  danger?: number
}>()

const RADAR_VIEW = 5.5 // cells from the centre to the rim
const RADAR = { wall: '#2b2f35', wallTop: '#353a41', path: '#8b9198', fog: '#0c0e11' }

const canvas = ref<HTMLCanvasElement | null>(null)
const box = ref<HTMLDivElement | null>(null)
let ro: ResizeObserver | null = null

const COLORS = {
  adventure: { wall: '#6f7468', wallTop: '#8a9083', path: '#e3d3a6', fog: '#11140f', grid: 'rgba(0,0,0,0.08)' },
  hedge: { wall: '#2f6b2a', wallTop: '#3f8a36', path: '#d8e8b9', fog: '#0d140c', grid: 'rgba(0,0,0,0.08)' },
}
const HEADING_VEC: [number, number][] = [[0, -1], [1, 0], [0, 1], [-1, 0]]

// the radar glides to your new cell instead of jumping
const view = { x: 0, y: 0 }
let anim = 0
let ready = false

function draw() {
  if (props.radar) {
    const [tx, ty] = props.pos
    if (!ready) { view.x = tx; view.y = ty; ready = true }
    if (!anim && (view.x !== tx || view.y !== ty)) anim = requestAnimationFrame(glide)
    drawRadar()
    return
  }
  const c = canvas.value
  const wrap = box.value
  if (!c || !wrap) return
  const px = Math.max(60, Math.min(wrap.clientWidth, wrap.clientHeight))
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  if (c.width !== Math.round(px * dpr)) {
    c.width = c.height = Math.round(px * dpr)
    c.style.width = c.style.height = `${px}px`
  }
  const g = c.getContext('2d')!
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  const n = props.size
  const cell = px / n
  const col = COLORS[props.theme]
  const known = (x: number, y: number) => props.seen.has(`${x},${y}`)
  // a wall is shown once a path next to it has been explored (same rule as the 3D view)
  const wallKnown = (x: number, y: number) => known(x, y) || [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) =>
    props.grid[y + dy!]?.[x + dx!] === '.' && known(x + dx!, y + dy!))

  g.fillStyle = col.fog
  g.fillRect(0, 0, px, px)
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const wall = props.grid[y]?.[x] === '#'
      if (!props.reveal && !(wall ? wallKnown(x, y) : known(x, y))) continue
      g.fillStyle = wall ? col.wall : col.path
      g.fillRect(x * cell, y * cell, cell + 0.5, cell + 0.5)
      if (wall) { // a lighter top edge gives the walls a little depth
        g.fillStyle = col.wallTop
        g.fillRect(x * cell, y * cell, cell + 0.5, cell * 0.35)
      }
    }
  if (props.large) { // faint grid on the big map
    g.strokeStyle = col.grid
    g.lineWidth = 1
    for (let i = 1; i < n; i++) {
      g.beginPath(); g.moveTo(i * cell, 0); g.lineTo(i * cell, px); g.stroke()
      g.beginPath(); g.moveTo(0, i * cell); g.lineTo(px, i * cell); g.stroke()
    }
  }

  const center = (x: number, y: number) => [(x + 0.5) * cell, (y + 0.5) * cell] as const
  // start
  {
    const [cx, cy] = center(...props.start)
    g.fillStyle = '#2fd38a'
    g.fillRect(cx - cell * 0.32, cy - cell * 0.32, cell * 0.64, cell * 0.64)
    g.fillStyle = '#0b3d27'
    g.font = `bold ${cell * 0.55}px Inter, sans-serif`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillText('S', cx, cy + 0.5)
  }
  // items you have discovered
  for (const [k, v] of Object.entries(props.items)) {
    const [x, y] = k.split(',').map(Number) as [number, number]
    if (v !== 'V' && !props.reveal && !known(x, y)) continue // the server only sends the exit when you may see it
    const [cx, cy] = center(x, y)
    if (v === 'V') { // the exit: a gold frame round the cell (visible even under your arrow) and a glowing star
      g.strokeStyle = '#ffcf4d'
      g.lineWidth = Math.max(1.5, cell * 0.12)
      g.strokeRect(x * cell + 1, y * cell + 1, cell - 2, cell - 2)
      g.save()
      g.shadowColor = '#ffcf4d'
      g.shadowBlur = cell * 0.8
      star(g, cx, cy, cell * 0.48, '#ffcf4d', '#7a4b00')
      g.restore()
    } else if (v === 'K') {
      g.fillStyle = '#ffcf4d'
      g.beginPath(); g.arc(cx, cy, cell * 0.22, 0, Math.PI * 2); g.fill()
      g.strokeStyle = '#7a4b00'; g.lineWidth = 1; g.stroke()
    } else if (v === '?') {
      g.fillStyle = '#ffb347'
      g.beginPath()
      g.moveTo(cx, cy - cell * 0.3); g.lineTo(cx + cell * 0.22, cy); g.lineTo(cx, cy + cell * 0.3); g.lineTo(cx - cell * 0.22, cy)
      g.closePath(); g.fill()
    } else if (v === 'C') {
      g.fillStyle = '#8fd3ff'
      g.fillRect(cx - cell * 0.22, cy - cell * 0.12, cell * 0.44, cell * 0.24)
    }
  }
  // phantoms you can currently see
  for (const o of props.ghosts) {
    if (!props.reveal && Math.abs(o.x - props.pos[0]) + Math.abs(o.y - props.pos[1]) > props.sight + 1) continue
    const [cx, cy] = center(o.x, o.y)
    g.fillStyle = '#ff3048'
    g.beginPath(); g.arc(cx, cy, cell * 0.28, 0, Math.PI * 2); g.fill()
  }
  // you: an arrow pointing the way you face
  {
    const [cx, cy] = center(...props.pos)
    const [dx, dy] = HEADING_VEC[props.heading] ?? [0, -1]
    const a = Math.atan2(dy, dx)
    const r = cell * 0.62
    g.save()
    g.translate(cx, cy)
    g.rotate(a)
    g.shadowColor = 'rgba(0,0,0,0.6)'
    g.shadowBlur = 4
    g.fillStyle = '#ff7a1a'
    g.strokeStyle = '#fff'
    g.lineWidth = Math.max(1.2, cell * 0.1)
    g.beginPath()
    g.moveTo(r, 0); g.lineTo(-r * 0.6, r * 0.62); g.lineTo(-r * 0.25, 0); g.lineTo(-r * 0.6, -r * 0.62)
    g.closePath(); g.fill(); g.stroke()
    g.restore()
  }
}

function glide() {
  const [tx, ty] = props.pos
  // a big jump (sent back to the start) snaps straight there
  if (Math.abs(tx - view.x) + Math.abs(ty - view.y) > 3) { view.x = tx; view.y = ty }
  view.x += (tx - view.x) * 0.3
  view.y += (ty - view.y) * 0.3
  if (Math.abs(tx - view.x) < 0.01 && Math.abs(ty - view.y) < 0.01) { view.x = tx; view.y = ty }
  drawRadar()
  anim = view.x !== tx || view.y !== ty ? requestAnimationFrame(glide) : 0
}

function drawRadar() {
  const c = canvas.value
  const wrap = box.value
  if (!c || !wrap) return
  const px = Math.max(60, Math.min(wrap.clientWidth, wrap.clientHeight))
  const dpr = Math.min(window.devicePixelRatio || 1, 2)
  if (c.width !== Math.round(px * dpr)) {
    c.width = c.height = Math.round(px * dpr)
    c.style.width = c.style.height = `${px}px`
  }
  const g = c.getContext('2d')!
  g.setTransform(dpr, 0, 0, dpr, 0, 0)
  g.clearRect(0, 0, px, px)
  const mid = px / 2
  const rim = mid - 2
  const cell = rim / RADAR_VIEW
  // screen position of the centre of a cell (you are always in the middle)
  const sx = (x: number) => mid + (x - view.x) * cell
  const sy = (y: number) => mid + (y - view.y) * cell
  const known = (x: number, y: number) => props.seen.has(`${x},${y}`)
  const wallKnown = (x: number, y: number) => [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([dx, dy]) =>
    props.grid[y + dy!]?.[x + dx!] === '.' && known(x + dx!, y + dy!))

  g.save()
  g.beginPath(); g.arc(mid, mid, rim, 0, Math.PI * 2); g.clip()
  g.fillStyle = RADAR.fog
  g.fillRect(0, 0, px, px)

  // the explored maze around you
  const reach = Math.ceil(RADAR_VIEW) + 1
  const cx0 = Math.round(view.x)
  const cy0 = Math.round(view.y)
  for (let y = cy0 - reach; y <= cy0 + reach; y++)
    for (let x = cx0 - reach; x <= cx0 + reach; x++) {
      const v = props.grid[y]?.[x]
      if (v === undefined) continue
      const wall = v === '#'
      if (!props.reveal && !(wall ? wallKnown(x, y) : known(x, y))) continue
      const X = sx(x) - cell / 2
      const Y = sy(y) - cell / 2
      g.fillStyle = wall ? RADAR.wall : RADAR.path
      g.fillRect(X, Y, cell + 0.6, cell + 0.6)
      if (wall) { g.fillStyle = RADAR.wallTop; g.fillRect(X, Y, cell + 0.6, cell * 0.3) }
    }

  // soft dark edge, like a scope
  const vig = g.createRadialGradient(mid, mid, rim * 0.55, mid, mid, rim)
  vig.addColorStop(0, 'rgba(0,0,0,0)')
  vig.addColorStop(1, 'rgba(0,0,0,0.6)')
  g.fillStyle = vig
  g.fillRect(0, 0, px, px)

  // phantoms in range (the radar senses them through the fog)
  const t = Date.now()
  for (const o of props.ghosts) {
    const dx = o.x - view.x
    const dy = o.y - view.y
    if (Math.hypot(dx, dy) > RADAR_VIEW - 0.3) continue
    const stunned = (o.stunUntil ?? 0) > t
    const X = sx(o.x)
    const Y = sy(o.y)
    g.save()
    g.shadowColor = stunned ? '#b9a7ff' : '#ff2840'
    g.shadowBlur = cell * 0.9
    g.fillStyle = stunned ? '#9c8ad6' : '#ff3048'
    g.beginPath(); g.arc(X, Y, cell * 0.32, 0, Math.PI * 2); g.fill()
    g.restore()
    g.strokeStyle = 'rgba(255,255,255,0.85)'
    g.lineWidth = 1
    g.stroke()
  }

  // your view cone and you
  const [hx, hy] = HEADING_VEC[props.heading] ?? [0, -1]
  const a = Math.atan2(hy, hx)
  const cone = g.createRadialGradient(mid, mid, 0, mid, mid, cell * 2.6)
  cone.addColorStop(0, 'rgba(150,215,90,0.55)')
  cone.addColorStop(1, 'rgba(150,215,90,0.08)')
  g.fillStyle = cone
  g.beginPath(); g.moveTo(mid, mid); g.arc(mid, mid, cell * 2.6, a - 0.6, a + 0.6); g.closePath(); g.fill()
  g.save()
  g.shadowColor = '#7fe8ff'
  g.shadowBlur = 8
  g.fillStyle = '#7fe8ff'
  g.beginPath(); g.arc(mid, mid, Math.max(3.5, cell * 0.28), 0, Math.PI * 2); g.fill()
  g.restore()
  g.strokeStyle = '#fff'
  g.lineWidth = 1.5
  g.stroke()
  g.restore() // end of the round clip

  // the exit: on the radar, or pinned to the rim pointing the way
  for (const [k, v] of Object.entries(props.items)) {
    if (v !== 'V') continue
    const [x, y] = k.split(',').map(Number) as [number, number]
    let X = sx(x)
    let Y = sy(y)
    const d = Math.hypot(X - mid, Y - mid)
    const edge = rim - cell * 0.55
    const off = d > edge
    if (off) { X = mid + ((X - mid) / d) * edge; Y = mid + ((Y - mid) / d) * edge }
    g.save()
    g.shadowColor = '#ffcf4d'
    g.shadowBlur = cell * 0.9
    star(g, X, Y, Math.max(5, cell * (off ? 0.42 : 0.5)), '#ffcf4d', '#7a4b00')
    g.restore()
  }

  // the rim, red when a phantom is close
  const danger = props.danger ?? 0
  g.lineWidth = 3
  g.strokeStyle = danger > 0 ? `rgba(255, ${Math.round(110 - 80 * danger)}, ${Math.round(120 - 90 * danger)}, 1)` : '#8fd0ff'
  g.beginPath(); g.arc(mid, mid, rim - 1, 0, Math.PI * 2); g.stroke()
  // north marker
  g.fillStyle = 'rgba(255,255,255,0.8)'
  g.font = `bold ${Math.max(8, px * 0.075)}px Inter, sans-serif`
  g.textAlign = 'center'
  g.textBaseline = 'top'
  g.fillText('N', mid, 6)
}

function star(g: CanvasRenderingContext2D, cx: number, cy: number, r: number, fill: string, stroke: string) {
  g.beginPath()
  for (let i = 0; i < 10; i++) {
    const rr = i % 2 ? r * 0.45 : r
    const a = -Math.PI / 2 + (i * Math.PI) / 5
    g.lineTo(cx + Math.cos(a) * rr, cy + Math.sin(a) * rr)
  }
  g.closePath()
  g.fillStyle = fill
  g.fill()
  g.strokeStyle = stroke
  g.lineWidth = 1
  g.stroke()
}

// redraw whenever anything on the map changes (position, explored cells, items, phantoms)
watch(() => [props.pos.join(), props.heading, props.seen.size, Object.keys(props.items).join(), props.reveal, props.danger,
  props.theme, props.ghosts.map(o => `${o.x},${o.y},${o.stunUntil ?? 0}`).join(';'), props.grid.join('')], () => draw())

onMounted(() => {
  draw()
  ro = new ResizeObserver(() => draw())
  ro.observe(box.value!)
})
onBeforeUnmount(() => { ro?.disconnect(); cancelAnimationFrame(anim) })
</script>

<template>
  <div ref="box" class="minimap" :class="{ large, radar, danger: radar && (danger ?? 0) > 0 }">
    <canvas ref="canvas" role="img" :aria-label="`Map of the maze. You are at column ${pos[0]}, row ${pos[1]}.`" />
  </div>
</template>

<style scoped>
.minimap { width: 100%; height: 100%; display: grid; place-items: center; }
.minimap.radar canvas { border-radius: 50%; image-rendering: auto; }
canvas { display: block; border-radius: 6px; image-rendering: pixelated; }
.radar canvas { box-shadow: 0 0 0 2px rgba(10, 20, 30, 0.6), 0 6px 18px rgba(0, 0, 0, 0.5); transition: box-shadow 0.3s; }
.radar.danger canvas { animation: alarm 0.8s ease-in-out infinite; }
@keyframes alarm {
  0%, 100% { box-shadow: 0 0 0 2px rgba(255, 40, 64, 0.5), 0 0 10px rgba(255, 40, 64, 0.4); }
  50% { box-shadow: 0 0 0 4px rgba(255, 40, 64, 0.9), 0 0 26px rgba(255, 40, 64, 0.8); }
}
@media (prefers-reduced-motion: reduce) { .radar.danger canvas { animation: none; box-shadow: 0 0 0 4px #ff2840; } }
</style>
