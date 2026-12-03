<script setup lang="ts">
// The Mind Maze in 3D (Three.js). One engine, two looks:
//   adventure: low mossy ruins in a sunny meadow, camera above and behind, map-aligned controls
//   hedge:     tall hedge walls, camera right behind the hero's back, turn-and-walk controls
// This component only draws. maze.vue owns the game state (position, keys, hearts, clock),
// so switching views rebuilds the scenery and never resets the game.
// Every model is built from simple shapes and canvas-drawn textures (no model or image files).
import * as THREE from 'three'

interface Ghost { x: number; y: number; stunUntil?: number }
type View = 'adventure' | 'hedge'
const props = defineProps<{
  view: View
  grid: string[]
  size: number
  pos: [number, number]
  heading: number // 0 up, 1 right, 2 down, 3 left (map directions)
  start: [number, number]
  ghosts: Ghost[]
  items: Record<string, string>
  seen: Set<string>
  sight: number
  torch: boolean
  over: boolean
  avatar?: string
  safe: boolean
  punchAt: number
  hurtAt: number
  vaultReady: boolean
}>()

const host = ref<HTMLDivElement | null>(null)
const noGl = ref(false)

const HEADING_VEC: [number, number][] = [[0, -1], [1, 0], [0, 1], [-1, 0]]
const yawOf = (h: number) => Math.atan2(HEADING_VEC[h]![0], HEADING_VEC[h]![1])
const ROBE = new THREE.Color('#b31d33')
const GLOW = new THREE.Color('#4a0612')
const POOL = new THREE.Color('#ff3048')
const STUN_ROBE = new THREE.Color('#5c6a8f')
const STUN_GLOW = new THREE.Color('#101830')
const STUN_POOL = new THREE.Color('#7f8cff')
const CUT_H = 0.3 // adventure: walls right in front of the camera are lowered so the hero is never hidden

const LOOKS = {
  adventure: {
    wallH: 0.8, sky: ['#5fa9e3', '#bfe0f2', '#f8deb0'], fog: '#d9e7e2', fogNear: 13, fogFar: 32,
    hemi: ['#d4ebff', '#5d7d36', 1.15] as const, sun: ['#fff0cf', 2.7] as const, exposure: 1.0,
  },
  hedge: {
    wallH: 2.3, sky: ['#3f8fdc', '#9fd0f2', '#e9f4f4'], fog: '#d2e5ee', fogNear: 11, fogFar: 34,
    hemi: ['#dcefff', '#46682c', 1.2] as const, sun: ['#fff5de', 2.9] as const, exposure: 1.0,
  },
}

// Three.js objects are kept out of Vue's reactivity on purpose (plain variables, not refs).
let renderer: THREE.WebGLRenderer | null = null
let scene: THREE.Scene
let camera: THREE.PerspectiveCamera
let world: THREE.Group | null = null
let walls: THREE.InstancedMesh | null = null
let bushes: THREE.InstancedMesh | null = null
let wallCells: [number, number][] = []
const bushOf = new Map<number, { i: number; m: THREE.Matrix4 }>() // wall index -> bush on top of it (adventure)
let hero: ReturnType<typeof makeHero> | null = null
let phantoms: ReturnType<typeof makePhantom>[] = []
const itemMeshes = new Map<string, { kind: string; group: THREE.Group; spin?: THREE.Object3D }>()
let hemi: THREE.HemisphereLight
let sun: THREE.DirectionalLight
let heroLight: THREE.PointLight
let vaultLight: THREE.PointLight
let shock: THREE.Mesh
let butterflies: THREE.Points | null = null
let builtView: View = 'adventure'
let raf = 0
let ro: ResizeObserver | null = null
let cellSig = ''
const lite = typeof window !== 'undefined' && (matchMedia('(pointer: coarse)').matches || window.innerWidth < 800)
const heroAt = new THREE.Vector3()
const camAt = new THREE.Vector3()
const camLook = new THREE.Vector3()
let camYaw = 0
let camDist = 2.4
let camHeight = 2
let camRoom = 2
let lastT = performance.now()
let lastPunch = 0 // performance.now() of the last punch
let seenPunch = 0 // the punchAt prop it came from
let lastHurt = 0
let shakeUntil = 0
let shakePower = 0
let rng = 1

/** Seeded random so the scenery for one maze looks the same after switching views back and forth. */
function rand() {
  rng = (rng * 16807) % 2147483647
  return (rng - 1) / 2147483646
}

// ---------- textures, drawn on a canvas ----------

function canvasTexture(draw: (g: CanvasRenderingContext2D, n: number) => void, n = 128, repeat = false) {
  const c = document.createElement('canvas')
  c.width = c.height = n
  draw(c.getContext('2d')!, n)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 8
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping
  return t
}

const pick = <T,>(a: T[]) => a[Math.floor(Math.random() * a.length)]!

function skyTexture(stops: string[]) {
  return canvasTexture((g, n) => {
    const grad = g.createLinearGradient(0, 0, 0, n)
    stops.forEach((c, i) => grad.addColorStop(i / (stops.length - 1), c))
    g.fillStyle = grad
    g.fillRect(0, 0, n, n)
    // a few soft clouds
    for (let i = 0; i < 7; i++) {
      const x = Math.random() * n
      const y = n * (0.12 + Math.random() * 0.35)
      const r = g.createRadialGradient(x, y, 0, x, y, n * 0.12)
      r.addColorStop(0, 'rgba(255,255,255,0.55)')
      r.addColorStop(1, 'rgba(255,255,255,0)')
      g.fillStyle = r
      g.fillRect(x - n * 0.2, y - n * 0.1, n * 0.4, n * 0.2)
    }
  }, 256)
}

function grassTexture(base = '#4c8a2c') {
  return canvasTexture((g, n) => {
    g.fillStyle = base
    g.fillRect(0, 0, n, n)
    for (let i = 0; i < 260; i++) { // soft patches
      g.fillStyle = pick(['rgba(30,70,20,0.18)', 'rgba(120,170,60,0.16)', 'rgba(70,120,30,0.2)'])
      g.beginPath()
      g.ellipse(Math.random() * n, Math.random() * n, 6 + Math.random() * 14, 4 + Math.random() * 10, Math.random() * 3, 0, Math.PI * 2)
      g.fill()
    }
    g.lineWidth = 1.2
    for (let i = 0; i < 2600; i++) { // little blades
      const x = Math.random() * n
      const y = Math.random() * n
      g.strokeStyle = pick(['#3d7a22', '#5a9c35', '#6fb043', '#2f6419', '#80bf4f'])
      g.beginPath()
      g.moveTo(x, y)
      g.lineTo(x + (Math.random() - 0.5) * 3, y - 3 - Math.random() * 4)
      g.stroke()
    }
  }, 256, true)
}

function pathTexture(kind: View) {
  return canvasTexture((g, n) => {
    if (kind === 'adventure') { // sandy cobbles
      g.fillStyle = '#9c8457'
      g.fillRect(0, 0, n, n)
      for (let i = 0; i < 26; i++) {
        const l = 150 + Math.floor(Math.random() * 45)
        g.fillStyle = `rgb(${l},${l - 18},${l - 52})`
        g.strokeStyle = 'rgba(60,45,25,0.55)'
        g.lineWidth = 2
        g.beginPath()
        g.ellipse(Math.random() * n, Math.random() * n, 10 + Math.random() * 12, 8 + Math.random() * 10, Math.random() * 3, 0, Math.PI * 2)
        g.fill()
        g.stroke()
      }
    } else { // trodden grass with bare patches
      g.fillStyle = '#5f8b37'
      g.fillRect(0, 0, n, n)
      for (let i = 0; i < 18; i++) {
        g.fillStyle = pick(['rgba(140,115,70,0.45)', 'rgba(120,98,60,0.4)'])
        g.beginPath()
        g.ellipse(Math.random() * n, Math.random() * n, 8 + Math.random() * 18, 6 + Math.random() * 12, Math.random() * 3, 0, Math.PI * 2)
        g.fill()
      }
    }
    g.lineWidth = 1.2
    for (let i = 0; i < (kind === 'adventure' ? 260 : 1100); i++) {
      const x = Math.random() * n
      const y = Math.random() * n
      // adventure: grass only creeps in at the edges of the path
      if (kind === 'adventure' && x > 14 && x < n - 14 && y > 14 && y < n - 14) continue
      g.strokeStyle = pick(['#4c8a2c', '#6aa83f', '#3a7420'])
      g.beginPath()
      g.moveTo(x, y)
      g.lineTo(x + (Math.random() - 0.5) * 3, y - 3 - Math.random() * 4)
      g.stroke()
    }
  }, 256)
}

function stoneTexture() { // mossy ruin blocks
  return canvasTexture((g, n) => {
    g.fillStyle = '#4b4d4a'
    g.fillRect(0, 0, n, n)
    const rows = 3
    const h = n / rows
    for (let r = 0; r < rows; r++) {
      const off = r % 2 ? n / 4 : 0
      for (let i = -1; i < 3; i++) {
        const l = 128 + Math.floor((Math.random() - 0.5) * 30)
        g.fillStyle = `rgb(${l},${l + 2},${l - 6})`
        g.fillRect(i * (n / 2) + off + 2, r * h + 2, n / 2 - 4, h - 4)
      }
    }
    for (let i = 0; i < 70; i++) { // moss, heavier towards the top
      const y = Math.random() ** 2 * n
      g.fillStyle = pick(['rgba(80,130,40,0.55)', 'rgba(100,150,50,0.45)', 'rgba(60,105,30,0.5)'])
      g.beginPath()
      g.ellipse(Math.random() * n, y, 4 + Math.random() * 10, 3 + Math.random() * 6, Math.random() * 3, 0, Math.PI * 2)
      g.fill()
    }
    for (let i = 0; i < 400; i++) {
      g.fillStyle = `rgba(0,0,0,${Math.random() * 0.18})`
      g.fillRect(Math.random() * n, Math.random() * n, 2, 2)
    }
  }, 256, true)
}

function leafTexture() { // dense hedge leaves
  return canvasTexture((g, n) => {
    g.fillStyle = '#1f4a1a'
    g.fillRect(0, 0, n, n)
    for (let i = 0; i < 2600; i++) {
      g.fillStyle = pick(['#2f6e27', '#3c8a30', '#24521d', '#4a9a38', '#2a611f', '#5aa844'])
      g.beginPath()
      g.ellipse(Math.random() * n, Math.random() * n, 3 + Math.random() * 4, 1.6 + Math.random() * 2.2, Math.random() * Math.PI, 0, Math.PI * 2)
      g.fill()
    }
    for (let i = 0; i < 220; i++) { // shadowy gaps between leaves
      g.fillStyle = 'rgba(8,25,6,0.5)'
      g.fillRect(Math.random() * n, Math.random() * n, 2, 2)
    }
  }, 256, true)
}

/** Box UVs are 0..1 on every face; stretch them by the box size so textures repeat instead of stretching. */
function boxWithTiledUV(w: number, h: number, d: number) {
  const geo = new THREE.BoxGeometry(w, h, d)
  const uv = geo.attributes.uv as THREE.BufferAttribute
  // face order: +x, -x, +y, -y, +z, -z (4 vertices each)
  const scale = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]]
  for (let f = 0; f < 6; f++)
    for (let v = 0; v < 4; v++) {
      const i = f * 4 + v
      uv.setXY(i, uv.getX(i) * scale[f]![0]!, uv.getY(i) * scale[f]![1]!)
    }
  return geo
}

let glowTex: THREE.Texture | null = null
function glowTexture() {
  glowTex ??= canvasTexture((g, n) => {
    const r = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2)
    r.addColorStop(0, 'rgba(255,255,255,1)')
    r.addColorStop(0.35, 'rgba(255,255,255,0.35)')
    r.addColorStop(1, 'rgba(255,255,255,0)')
    g.fillStyle = r
    g.fillRect(0, 0, n, n)
  }, 64)
  return glowTex
}

function glow(color: string, scale: number) {
  const s = new THREE.Sprite(new THREE.SpriteMaterial({
    map: glowTexture(), color, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  s.scale.setScalar(scale)
  return s
}

function glyph(ch: string, color: string) {
  const tex = canvasTexture((g, n) => {
    g.font = `bold ${n * 0.72}px Cinzel, Georgia, serif`
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.shadowColor = color
    g.shadowBlur = 18
    g.fillStyle = color
    g.fillText(ch, n / 2, n / 2 + 4)
  })
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false }))
  s.scale.setScalar(0.42)
  return s
}

// ---------- models ----------

const std = (color: string, extra: THREE.MeshStandardMaterialParameters = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.75, metalness: 0.05, ...extra })

function box(w: number, h: number, d: number, mat: THREE.Material, pivotTop = false) {
  const geo = new THREE.BoxGeometry(w, h, d)
  if (pivotTop) geo.translate(0, -h / 2, 0) // rotate around the top (shoulders, hips)
  const m = new THREE.Mesh(geo, mat)
  m.castShadow = true
  return m
}

/** Colours for the hero, taken from the player's pixel-art avatar. */
function heroColors(id?: string) {
  const a = AVATAR_BY_ID[id ?? 'runner'] ?? AVATAR_BY_ID.runner!
  const counts: Record<string, number> = {}
  for (const row of a.grid) for (const ch of row) if (ch !== '.' && ch !== 'k') counts[ch] = (counts[ch] ?? 0) + 1
  const order = Object.keys(counts).sort((p, q) => counts[q]! - counts[p]!)
  const main = a.palette[order[0]!] ?? '#3d6bff'
  const skin = a.palette.s ?? a.palette[order[1] ?? ''] ?? '#ffcc99'
  const accent = a.palette[order.find(c => c !== order[0] && c !== 's') ?? ''] ?? '#ffc857'
  return { main, skin, accent }
}

function makeHero(id?: string) {
  const c = heroColors(id)
  const g = new THREE.Group()
  const main = std(c.main)
  const dark = std('#1a1424')
  const skin = std(c.skin, { roughness: 0.6 })
  const accent = std(c.accent)

  const legL = box(0.13, 0.34, 0.15, dark, true); legL.position.set(-0.09, 0.36, 0)
  const legR = box(0.13, 0.34, 0.15, dark, true); legR.position.set(0.09, 0.36, 0)
  const body = box(0.36, 0.34, 0.22, main); body.position.y = 0.53
  const belt = box(0.37, 0.05, 0.23, accent); belt.position.y = 0.38
  const scarf = box(0.38, 0.06, 0.24, accent); scarf.position.y = 0.68
  const head = box(0.3, 0.27, 0.27, skin); head.position.y = 0.86
  const hair = box(0.32, 0.09, 0.29, main); hair.position.y = 1.0
  const eyeL = box(0.05, 0.06, 0.02, dark); eyeL.position.set(-0.07, 0.87, 0.14)
  const eyeR = box(0.05, 0.06, 0.02, dark); eyeR.position.set(0.07, 0.87, 0.14)
  const armL = box(0.1, 0.32, 0.12, main, true); armL.position.set(-0.24, 0.68, 0)
  const armR = box(0.1, 0.32, 0.12, main, true); armR.position.set(0.24, 0.68, 0)
  // a little torch in the right hand
  const stick = box(0.04, 0.2, 0.04, std('#5b3a22')); stick.position.set(0, -0.36, 0.06)
  const flame = new THREE.Mesh(new THREE.SphereGeometry(0.06, 10, 8),
    new THREE.MeshBasicMaterial({ color: '#ffb347' }))
  flame.position.set(0, -0.24, 0.06)
  const flameGlow = glow('#ff9a3c', 0.55)
  flameGlow.position.copy(flame.position)
  armR.add(stick, flame, flameGlow)
  g.add(legL, legR, body, belt, scarf, head, hair, eyeL, eyeR, armL, armR)
  // soft blob shadow so the hero sits on the floor even out of the moonlight
  const blob = new THREE.Mesh(new THREE.CircleGeometry(0.28, 20),
    new THREE.MeshBasicMaterial({ color: '#000', transparent: true, opacity: 0.45, depthWrite: false }))
  blob.rotation.x = -Math.PI / 2
  blob.position.y = 0.01
  g.add(blob)
  return { group: g, legL, legR, armL, armR, flame }
}

function makePhantom() {
  const g = new THREE.Group()
  const robe = new THREE.MeshStandardMaterial({ color: '#b31d33', emissive: '#4a0612', roughness: 0.55, fog: false, side: THREE.DoubleSide })
  const dark = new THREE.MeshStandardMaterial({ color: '#2a0710', emissive: '#14020a', roughness: 0.8, fog: false })
  const eye = new THREE.MeshBasicMaterial({ color: '#ffe066', fog: false })
  // a hooded robe that flares out at the bottom
  const body = new THREE.Mesh(new THREE.LatheGeometry([
    new THREE.Vector2(0.0, 0.9), new THREE.Vector2(0.16, 0.82), new THREE.Vector2(0.2, 0.6),
    new THREE.Vector2(0.27, 0.3), new THREE.Vector2(0.36, 0.08), new THREE.Vector2(0.3, 0.02), new THREE.Vector2(0.0, 0.05),
  ], 9), robe)
  body.castShadow = true
  const head = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 10), dark)
  head.position.set(0, 0.86, 0.04)
  const hornL = new THREE.Mesh(new THREE.ConeGeometry(0.04, 0.2, 6), robe)
  hornL.position.set(-0.11, 1.02, 0); hornL.rotation.z = 0.5
  const hornR = hornL.clone(); hornR.position.x = 0.11; hornR.rotation.z = -0.5
  const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.032, 8, 6), eye); eyeL.position.set(-0.06, 0.88, 0.17)
  const eyeR = eyeL.clone(); eyeR.position.x = 0.06
  const clawL = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.34, 5), robe)
  clawL.position.set(-0.26, 0.6, 0.12); clawL.rotation.set(1.2, 0, 0.6)
  const clawR = clawL.clone(); clawR.position.x = 0.26; clawR.rotation.z = -0.6
  const aura = glow('#ff2d55', 1.5)
  aura.position.y = 0.55
  aura.material.opacity = 0.55
  // shown while stunned: a spinning ring of stars over the head
  const stars = new THREE.Group()
  for (let i = 0; i < 5; i++) {
    const s = new THREE.Mesh(new THREE.OctahedronGeometry(0.045), new THREE.MeshBasicMaterial({ color: '#ffe066', fog: false }))
    const a = (i / 5) * Math.PI * 2
    s.position.set(Math.cos(a) * 0.2, 0, Math.sin(a) * 0.2)
    stars.add(s)
  }
  stars.position.y = 1.18
  stars.visible = false
  // a red glow on the ground instead of a real light: every extra light makes the whole scene slower to draw
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 1.6), new THREE.MeshBasicMaterial({
    map: glowTexture(), color: '#ff3048', transparent: true, opacity: 0.7, depthWrite: false, blending: THREE.AdditiveBlending,
  }))
  pool.rotation.x = -Math.PI / 2
  pool.position.y = 0.03
  g.add(body, head, hornL, hornR, eyeL, eyeR, clawL, clawR, aura, stars, pool)
  return { group: g, robe, stars, pool, aura, stunned: false, at: new THREE.Vector3(), seed: Math.random() * 10 }
}

function makeItem(kind: string) {
  const g = new THREE.Group()
  let spin: THREE.Object3D | undefined
  if (kind === '?') { // question stone: a rune pedestal with a floating crystal
    const base = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.3, 0.2, 6), std('#4b4660'))
    base.position.y = 0.1
    base.castShadow = true
    const crystal = new THREE.Mesh(new THREE.OctahedronGeometry(0.15),
      new THREE.MeshStandardMaterial({ color: '#ffd27a', emissive: '#c88a1e', emissiveIntensity: 1.2, roughness: 0.2, metalness: 0.3 }))
    crystal.position.y = 0.5
    crystal.scale.y = 1.5
    const q = glyph('?', '#ffd27a')
    q.position.y = 0.95
    const halo = glow('#ffb347', 1.1)
    halo.position.y = 0.5
    g.add(base, crystal, q, halo)
    spin = crystal
  } else if (kind === 'C') { // clue scroll
    const roll = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.42, 12), std('#e8d9b0', { roughness: 0.9 }))
    roll.rotation.z = Math.PI / 2
    const ribbon = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.06, 12), std('#b3202f'))
    ribbon.rotation.z = Math.PI / 2
    const s = new THREE.Group()
    s.add(roll, ribbon)
    s.position.y = 0.35
    const halo = glow('#8fd3ff', 0.8)
    halo.position.y = 0.35
    g.add(s, halo)
    spin = s
  } else if (kind === 'K') { // golden key
    const gold = new THREE.MeshStandardMaterial({ color: '#ffcf4d', emissive: '#7a5200', emissiveIntensity: 0.9, metalness: 0.85, roughness: 0.25 })
    const k = new THREE.Group()
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.09, 0.03, 8, 18), gold); ring.position.y = 0.15
    const shaft = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.26, 0.04), gold); shaft.position.y = -0.03
    const t1 = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.035, 0.04), gold); t1.position.set(0.05, -0.13, 0)
    const t2 = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.035, 0.04), gold); t2.position.set(0.04, -0.06, 0)
    k.add(ring, shaft, t1, t2)
    k.position.y = 0.5
    k.traverse(o => { o.castShadow = true })
    const halo = glow('#ffcf4d', 1.0)
    halo.position.y = 0.5
    g.add(k, halo)
    spin = k
  } else if (kind === 'V') { // the vault: an iron-bound chest on a rune circle
    const wood = std('#5b3a22', { roughness: 0.85 })
    const iron = std('#c9a227', { metalness: 0.7, roughness: 0.35 })
    const chest = new THREE.Group()
    const base = box(0.62, 0.32, 0.44, wood); base.position.y = 0.16
    const lid = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.62, 14, 1, false, 0, Math.PI), wood)
    lid.rotation.z = Math.PI / 2; lid.rotation.y = Math.PI / 2; lid.position.y = 0.32
    lid.castShadow = true
    const band1 = box(0.08, 0.34, 0.46, iron); band1.position.set(-0.2, 0.17, 0)
    const band2 = box(0.08, 0.34, 0.46, iron); band2.position.set(0.2, 0.17, 0)
    const lock = box(0.12, 0.14, 0.04, iron); lock.position.set(0, 0.3, 0.23)
    chest.add(base, lid, band1, band2, lock)
    const runes = new THREE.Mesh(new THREE.RingGeometry(0.42, 0.48, 40),
      new THREE.MeshBasicMaterial({ color: '#ff3048', transparent: true, opacity: 0.8, side: THREE.DoubleSide }))
    runes.rotation.x = -Math.PI / 2
    runes.position.y = 0.02
    runes.name = 'runes'
    g.add(chest, runes)
  }
  return { kind, group: g, spin }
}

// ---------- scenery ----------

function makeStart(poleH: number) {
  const g = new THREE.Group()
  const pad = new THREE.Mesh(new THREE.CylinderGeometry(0.44, 0.46, 0.05, 28), std('#d8d2c0', { roughness: 0.9 }))
  pad.position.y = 0.025
  pad.receiveShadow = true
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.3, 0.36, 28), new THREE.MeshBasicMaterial({ color: '#2fd38a' }))
  ring.rotation.x = -Math.PI / 2
  ring.position.y = 0.055
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.03, poleH, 8), std('#e9e4d4', { metalness: 0.4 }))
  pole.position.set(0.32, poleH / 2, -0.32)
  pole.castShadow = true
  const banner = new THREE.Mesh(new THREE.PlaneGeometry(0.55, 0.34, 6, 1),
    new THREE.MeshStandardMaterial({ color: '#2fd38a', side: THREE.DoubleSide, roughness: 0.8 }))
  banner.geometry.translate(0.275, 0, 0)
  banner.position.set(0.34, poleH - 0.2, -0.32)
  banner.name = 'banner'
  banner.castShadow = true
  g.add(pad, ring, pole, banner)
  return g
}

/** The exit (hedge view): a stone gate across the corridor with a glowing portal. */
function makeGate(acrossX: boolean, h: number) {
  const g = new THREE.Group()
  const stone = std('#c9c2ad', { roughness: 0.85 })
  const p1 = box(0.2, h + 0.4, 0.2, stone); p1.position.set(-0.44, (h + 0.4) / 2, 0)
  const p2 = box(0.2, h + 0.4, 0.2, stone); p2.position.set(0.44, (h + 0.4) / 2, 0)
  const top = box(1.12, 0.22, 0.26, stone); top.position.y = h + 0.5
  const portal = new THREE.Mesh(new THREE.PlaneGeometry(0.68, h + 0.3),
    new THREE.MeshBasicMaterial({ color: '#ff3048', transparent: true, opacity: 0.45, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending }))
  portal.position.y = (h + 0.3) / 2
  portal.name = 'portal'
  g.add(p1, p2, top, portal)
  if (!acrossX) g.rotation.y = Math.PI / 2
  return g
}

/** A light beam over the exit so it can be spotted from far away once discovered. */
function makeBeacon() {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.32, 9, 16, 1, true),
    new THREE.MeshBasicMaterial({ color: '#ff3048', transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false, blending: THREE.AdditiveBlending, fog: false }))
  m.position.y = 4.5
  m.name = 'beacon'
  return m
}

/** Trees, rocks, flowers and grass around (and in the adventure view, on top of) the maze. */
function addNature(view: View, wallH: number) {
  const n = props.size
  const isWall = (x: number, y: number) => props.grid[y]?.[x] === '#'
  const inMaze = (x: number, z: number) => x > -0.6 && x < n - 0.4 && z > -0.6 && z < n - 0.4
  const m = new THREE.Matrix4()
  const q = new THREE.Quaternion()
  const v = new THREE.Vector3()
  const sc = new THREE.Vector3()
  const col = new THREE.Color()

  // trees in a wide ring around the maze (and a few short ones on adventure walls)
  const spots: { x: number; z: number; s: number; pine: boolean }[] = []
  const ringCount = lite ? 46 : 90
  for (let tries = 0; spots.length < ringCount && tries < 2000; tries++) {
    const x = -10 + rand() * (n + 19)
    const z = -10 + rand() * (n + 19)
    if (x > -1.8 && x < n + 0.8 && z > -1.8 && z < n + 0.8) continue
    spots.push({ x, z, s: 0.9 + rand() * 0.9, pine: rand() < 0.45 })
  }
  if (view === 'adventure')
    for (let y = 1; y < n - 1; y++) for (let x = 1; x < n - 1; x++)
      if (isWall(x, y) && rand() < 0.07) spots.push({ x, z: y, s: 0.55 + rand() * 0.2, pine: rand() < 0.3 })
  const trunkGeo = new THREE.CylinderGeometry(0.09, 0.15, 1, 6)
  trunkGeo.translate(0, 0.5, 0)
  const trunks = new THREE.InstancedMesh(trunkGeo, std('#6b4a2e', { roughness: 0.95 }), spots.length)
  const roundGeo = new THREE.IcosahedronGeometry(0.8, 1)
  const pineGeo = new THREE.ConeGeometry(0.75, 1.9, 8)
  const leaves = new THREE.MeshStandardMaterial({ roughness: 0.85, flatShading: true })
  const rounds = new THREE.InstancedMesh(roundGeo, leaves, spots.length)
  const pines = new THREE.InstancedMesh(pineGeo, leaves, spots.length)
  let ri = 0
  let pi = 0
  spots.forEach((t, i) => {
    const onWall = inMaze(t.x, t.z)
    const base = onWall ? wallH : 0
    const trunkH = (t.pine ? 0.7 : 1.1) * t.s
    trunks.setMatrixAt(i, m.compose(v.set(t.x, base, t.z), q, sc.set(t.s, trunkH, t.s)))
    q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rand() * 6)
    if (t.pine) {
      pines.setMatrixAt(pi, m.compose(v.set(t.x, base + trunkH + 0.85 * t.s, t.z), q, sc.set(t.s, t.s, t.s)))
      pines.setColorAt(pi++, col.setHSL(0.3 + rand() * 0.05, 0.45, 0.22 + rand() * 0.08))
    } else {
      rounds.setMatrixAt(ri, m.compose(v.set(t.x, base + trunkH + 0.55 * t.s, t.z), q, sc.set(t.s, t.s * 0.9, t.s)))
      rounds.setColorAt(ri++, col.setHSL(0.24 + rand() * 0.08, 0.5, 0.3 + rand() * 0.1))
    }
    q.identity()
  })
  rounds.count = ri
  pines.count = pi
  for (const mesh of [trunks, rounds, pines]) { mesh.castShadow = true; mesh.receiveShadow = true; world!.add(mesh) }

  // rocks
  const rockSpots: [number, number, number][] = []
  for (let i = 0; i < (lite ? 30 : 60); i++) {
    const x = -8 + rand() * (n + 15)
    const z = -8 + rand() * (n + 15)
    if (inMaze(x, z) && !isWall(Math.round(x), Math.round(z))) continue
    rockSpots.push([x, z, 0.15 + rand() * 0.35])
  }
  const rocks = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(1, 0), std('#8d8f8a', { roughness: 0.95, flatShading: true }), rockSpots.length)
  rockSpots.forEach(([x, z, s], i) => {
    const onWall = inMaze(x, z)
    q.setFromEuler(new THREE.Euler(rand(), rand() * 6, rand()))
    rocks.setMatrixAt(i, m.compose(v.set(x, (onWall ? wallH : 0) + s * 0.35, z), q, sc.set(s, s * 0.7, s)))
    rocks.setColorAt(i, col.setHSL(0.1, 0.05, 0.42 + rand() * 0.15))
  })
  rocks.castShadow = rocks.receiveShadow = true
  world!.add(rocks)

  // flowers
  const flowerCount = lite ? 160 : 420
  const flowers = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.05, 0), new THREE.MeshStandardMaterial({ roughness: 0.6 }), flowerCount)
  let fi = 0
  for (let tries = 0; fi < flowerCount && tries < flowerCount * 4; tries++) {
    const x = -9 + rand() * (n + 17)
    const z = -9 + rand() * (n + 17)
    const cx = Math.round(x)
    const cz = Math.round(z)
    const onFloor = inMaze(x, z) && !isWall(cx, cz)
    // inside the maze, flowers only grow along the edges of the paths (hedge) or not at all (adventure)
    if (onFloor && (view === 'adventure' || (Math.abs(x - cx) < 0.36 && Math.abs(z - cz) < 0.36))) continue
    if (inMaze(x, z) && isWall(cx, cz) && view === 'hedge') continue
    const y = inMaze(x, z) && isWall(cx, cz) ? wallH + 0.03 : 0.12
    flowers.setMatrixAt(fi, m.compose(v.set(x, y, z), q.identity(), sc.setScalar(0.8 + rand() * 0.8)))
    flowers.setColorAt(fi++, col.set(pick(['#ffffff', '#ffd84a', '#ff7aa8', '#c48bff', '#ff9a3c', '#8fd3ff'])))
  }
  flowers.count = fi
  world!.add(flowers)

  // grass blades: little triangles, thousands of them in one draw call
  const blade = new THREE.BufferGeometry()
  blade.setAttribute('position', new THREE.Float32BufferAttribute([-0.035, 0, 0, 0.035, 0, 0, 0, 0.34, 0.03], 3))
  blade.computeVertexNormals()
  const bladeCount = (view === 'adventure' ? 9000 : 7000) / (lite ? 3 : 1)
  const grass = new THREE.InstancedMesh(blade, new THREE.MeshLambertMaterial({ side: THREE.DoubleSide }), bladeCount)
  let gi = 0
  for (let tries = 0; gi < bladeCount && tries < bladeCount * 3; tries++) {
    const x = -7 + rand() * (n + 13)
    const z = -7 + rand() * (n + 13)
    const cx = Math.round(x)
    const cz = Math.round(z)
    if (inMaze(x, z)) {
      if (isWall(cx, cz)) continue
      // keep the middle of the path clear so the floor still reads as a path
      if (Math.abs(x - cx) < 0.3 && Math.abs(z - cz) < 0.3) continue
    }
    q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rand() * 6.3)
    grass.setMatrixAt(gi, m.compose(v.set(x, 0, z), q, sc.set(1, 0.6 + rand() * 0.9, 1)))
    grass.setColorAt(gi++, col.setHSL(0.25 + rand() * 0.06, 0.55, 0.28 + rand() * 0.14))
  }
  grass.count = gi
  grass.receiveShadow = true
  world!.add(grass)

  // butterflies / pollen drifting in the sunlight
  const nPts = lite ? 40 : 90
  const pts = new Float32Array(nPts * 3)
  for (let i = 0; i < nPts; i++) {
    pts[i * 3] = (rand() - 0.5) * 12
    pts[i * 3 + 1] = 0.3 + rand() * 2.2
    pts[i * 3 + 2] = (rand() - 0.5) * 12
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.BufferAttribute(pts, 3))
  butterflies = new THREE.Points(geo, new THREE.PointsMaterial({ color: '#fff3b0', size: 0.06, transparent: true, opacity: 0.85, depthWrite: false }))
  world!.add(butterflies)
}

// ---------- building the world ----------

function disposeTree(root: THREE.Object3D) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    mesh.geometry?.dispose()
    const mats = Array.isArray(mesh.material) ? mesh.material : mesh.material ? [mesh.material] : []
    mats.forEach((mat) => {
      const withMap = mat as THREE.MeshStandardMaterial
      withMap.map?.dispose()
      mat.dispose()
    })
  })
}

function clearWorld() {
  if (!world) return
  scene.remove(world)
  disposeTree(world)
  world = null
  walls = bushes = null
  butterflies = null
  itemMeshes.clear()
  bushOf.clear()
  phantoms = []
  hero = null
}

function buildWorld() {
  clearWorld()
  const view = props.view
  builtView = view
  const look = LOOKS[view]
  rng = 1 + [...props.grid.join('')].reduce((h, ch, i) => (h * 31 + ch.charCodeAt(0) * (i + 7)) % 2147483646, 7)

  // sky, haze and light
  ;(scene.background as THREE.Texture | null)?.dispose?.()
  scene.background = skyTexture(look.sky)
  scene.fog = new THREE.Fog(look.fog, look.fogNear, look.fogFar)
  hemi.color.set(look.hemi[0]); hemi.groundColor.set(look.hemi[1]); hemi.intensity = look.hemi[2]
  sun.color.set(look.sun[0]); sun.intensity = look.sun[1]
  renderer!.toneMappingExposure = look.exposure

  world = new THREE.Group()
  scene.add(world)
  const n = props.size
  const mat4 = new THREE.Matrix4()

  // the ground: one big grass plane, plus path tiles on every open cell
  const groundTex = grassTexture(view === 'hedge' ? '#4f8f2e' : '#4c8a2c')
  groundTex.repeat.set((n + 40) / 2.5, (n + 40) / 2.5)
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(n + 40, n + 40), new THREE.MeshStandardMaterial({ map: groundTex, roughness: 1 }))
  ground.rotation.x = -Math.PI / 2
  ground.position.set((n - 1) / 2, -0.01, (n - 1) / 2)
  ground.receiveShadow = true
  world.add(ground)

  wallCells = []
  const floorCells: [number, number][] = []
  props.grid.forEach((row, y) => [...row].forEach((ch, x) => (ch === '#' ? wallCells : floorCells).push([x, y])))
  const tileGeo = new THREE.PlaneGeometry(1, 1)
  tileGeo.rotateX(-Math.PI / 2)
  const tiles = new THREE.InstancedMesh(tileGeo, new THREE.MeshStandardMaterial({ map: pathTexture(view), roughness: 0.95 }), floorCells.length)
  floorCells.forEach(([x, y], i) => tiles.setMatrixAt(i, mat4.makeTranslation(x, 0.004, y)))
  tiles.receiveShadow = true
  world.add(tiles)

  // walls: mossy ruins (adventure) or tall clipped hedges (hedge)
  const wallTex = view === 'hedge' ? leafTexture() : stoneTexture()
  if (view === 'hedge') wallTex.repeat.set(1, 1)
  walls = new THREE.InstancedMesh(boxWithTiledUV(1, look.wallH, 1),
    new THREE.MeshStandardMaterial({ map: wallTex, roughness: 0.9 }), wallCells.length)
  walls.castShadow = walls.receiveShadow = true
  const q = new THREE.Quaternion()
  wallCells.forEach(([x, y], i) => walls!.setMatrixAt(i, mat4.compose(new THREE.Vector3(x, look.wallH / 2, y), q, new THREE.Vector3(1, 1, 1))))
  world.add(walls)

  if (view === 'hedge') { // soft rounded tops so the hedges don't look like plain boxes
    const tops = new THREE.InstancedMesh(new THREE.SphereGeometry(0.62, 10, 6, 0, Math.PI * 2, 0, Math.PI / 2),
      new THREE.MeshStandardMaterial({ map: leafTexture(), roughness: 0.9 }), wallCells.length)
    wallCells.forEach(([x, y], i) => tops.setMatrixAt(i, mat4.compose(new THREE.Vector3(x, look.wallH - 0.08, y), q,
      new THREE.Vector3(0.86 + rand() * 0.08, 0.3 + rand() * 0.16, 0.86 + rand() * 0.08))))
    tops.castShadow = true
    world.add(tops)
  } else { // bushes growing on the ruins
    const picks = wallCells.map((c, i) => [c, i] as const).filter(() => rand() < 0.38)
    bushes = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.42, 1),
      new THREE.MeshStandardMaterial({ roughness: 0.85, flatShading: true }), picks.length)
    const col = new THREE.Color()
    picks.forEach(([[x, y], wi], i) => {
      const s = 0.65 + rand() * 0.45
      const m = new THREE.Matrix4().compose(new THREE.Vector3(x + (rand() - 0.5) * 0.3, look.wallH + 0.12, y + (rand() - 0.5) * 0.3), q, new THREE.Vector3(s, s * 0.75, s))
      bushes!.setMatrixAt(i, m)
      bushes!.setColorAt(i, col.setHSL(0.25 + rand() * 0.07, 0.5, 0.26 + rand() * 0.1))
      bushOf.set(wi, { i, m })
    })
    bushes.castShadow = true
    world.add(bushes)
  }

  addNature(view, look.wallH)

  // start marker
  const startMark = makeStart(view === 'hedge' ? look.wallH + 0.9 : 1.6)
  startMark.position.set(props.start[0], 0, props.start[1])
  world.add(startMark)

  hero = makeHero(props.avatar)
  heroAt.set(props.pos[0], 0, props.pos[1])
  hero.group.position.copy(heroAt)
  hero.group.rotation.y = yawOf(props.heading)
  world.add(hero.group)

  phantoms = props.ghosts.map(() => makePhantom())
  phantoms.forEach((p, i) => {
    const o = props.ghosts[i]!
    p.at.set(o.x, 0, o.y)
    p.group.position.copy(p.at)
    world!.add(p.group)
  })
  cellSig = ''
  camYaw = yawOf(props.heading)
  camRoom = roomBehind()
  ;[camDist, camHeight] = camRoom >= 2 ? [2.4, 1.95] : camRoom === 1 ? [1.3, 2.75] : [0.85, 4.3]
  const want = cameraTarget()
  camAt.copy(want.at)
  camLook.copy(want.look)
  warmUp()
}

/** Compile every material once up front (including the punch ring and stun stars, normally hidden),
 *  so nothing stalls the first time they appear. */
function warmUp() {
  if (!renderer) return
  const hidden = [shock, ...phantoms.map(p => p.stars)]
  hidden.forEach(o => (o.visible = true))
  camera.position.copy(camAt)
  camera.lookAt(camLook)
  renderer.compile(scene, camera)
  hidden.forEach(o => (o.visible = false))
}

/** Adventure: lower the walls just in front of the camera so the hero is never hidden. */
function refreshCells() {
  const sig = `${props.pos}|${builtView}|${props.torch}|${props.over}`
  if (sig === cellSig || !walls) return
  cellSig = sig
  if (builtView !== 'adventure') return
  const wallH = LOOKS.adventure.wallH
  const all = props.torch || props.over
  const m = new THREE.Matrix4()
  const q = new THREE.Quaternion()
  const hidden = new THREE.Matrix4().makeScale(0, 0, 0)
  wallCells.forEach(([x, y], i) => {
    const cut = !all && y > props.pos[1] && y <= props.pos[1] + 1 && Math.abs(x - props.pos[0]) <= 1
    const h = cut ? CUT_H : wallH
    walls!.setMatrixAt(i, m.compose(new THREE.Vector3(x, h / 2, y), q, new THREE.Vector3(1, h / wallH, 1)))
    const b = bushOf.get(i)
    if (b && bushes) bushes.setMatrixAt(b.i, cut ? hidden : b.m)
  })
  walls.instanceMatrix.needsUpdate = true
  if (bushes) bushes.instanceMatrix.needsUpdate = true
}

/** Add models for items that appeared, drop the ones that were picked up. */
function refreshItems() {
  if (!world) return
  const wallH = LOOKS[builtView].wallH
  for (const [k, v] of Object.entries(props.items)) {
    const existing = itemMeshes.get(k)
    if (existing?.kind === v) continue
    if (existing) { world.remove(existing.group); disposeTree(existing.group) }
    const item = makeItem(v)
    const [x, y] = k.split(',').map(Number) as [number, number]
    if (v === 'V') {
      if (builtView === 'hedge') {
        const acrossX = props.grid[y]?.[x - 1] === '#' && props.grid[y]?.[x + 1] === '#'
        item.group.add(makeGate(acrossX, wallH))
      }
      item.group.add(makeBeacon())
    }
    item.group.position.set(x, 0, y)
    world.add(item.group)
    itemMeshes.set(k, item)
  }
  for (const [k, item] of itemMeshes) {
    if (!props.items[k]) { world.remove(item.group); disposeTree(item.group); itemMeshes.delete(k) }
  }
  const vault = Object.entries(props.items).find(([, v]) => v === 'V')
  if (vault) {
    const [x, y] = vault[0].split(',').map(Number)
    vaultLight.position.set(x!, 1.2, y!)
  }
}

/** Free cells behind the hero (hedge view), so the camera never ends up inside a hedge. */
function roomBehind() {
  const [bx, by] = HEADING_VEC[(props.heading + 2) % 4]!
  let free = 0
  for (let i = 1; i <= 3; i++) {
    if (props.grid[props.pos[1] + by * i]?.[props.pos[0] + bx * i] !== '.') break
    free = i
  }
  return free
}

function cameraTarget() {
  const aspect = camera ? camera.aspect : 1.5
  const n = props.size
  const mid = (n - 1) / 2
  if (props.torch || props.over) { // overview of the whole maze
    const k = aspect < 1 ? 1.7 : 1.15
    return { at: new THREE.Vector3(mid, n * 1.05 * k, mid + n * 0.55 * k), look: new THREE.Vector3(mid, 0, mid - 0.5) }
  }
  if (builtView === 'hedge') {
    // Right behind the hero's back, inside the corridor. With a hedge close behind, the camera
    // moves up and over it and looks down more steeply, so the hedge never ends up between camera and hero.
    const back = new THREE.Vector3(-Math.sin(camYaw), 0, -Math.cos(camYaw))
    const ahead = camRoom >= 2 ? 2.2 : camRoom === 1 ? 1.4 : 0.7
    return {
      at: heroAt.clone().addScaledVector(back, camDist).setY(camHeight),
      look: heroAt.clone().addScaledVector(back, -ahead).setY(0.6),
    }
  }
  const k = aspect < 1 ? 1.45 : aspect < 1.3 ? 1.15 : 1 // see a bit more on tall screens
  return { at: heroAt.clone().add(new THREE.Vector3(0, 5.2 * k, 4.3 * k)), look: heroAt.clone().setY(0.4) }
}

// ---------- the frame loop ----------

function frame() {
  raf = requestAnimationFrame(frame)
  if (!renderer || !hero || document.hidden) return
  const t = performance.now()
  const dt = Math.min(0.05, (t - lastT) / 1000)
  lastT = t
  const time = t / 1000

  refreshCells()
  refreshItems()
  // punchAt is a Date.now() time from the page; the animation runs on performance.now(), so note when we saw it
  if (props.punchAt && props.punchAt !== seenPunch) { seenPunch = props.punchAt; lastPunch = t; shakeUntil = t + 160; shakePower = 0.07 }

  // hero: walk toward the current cell, snap if teleported (caught or a wrong guess)
  const target = new THREE.Vector3(props.pos[0], 0, props.pos[1])
  const gap = target.clone().sub(heroAt)
  const dist = gap.length()
  const walking = dist > 0.02
  if (dist > 3) heroAt.copy(target)
  else if (walking) heroAt.add(gap.multiplyScalar(Math.min(1, (7.5 * dt) / dist)))
  hero.group.position.copy(heroAt)
  let turn = yawOf(props.heading) - hero.group.rotation.y
  turn = Math.atan2(Math.sin(turn), Math.cos(turn))
  hero.group.rotation.y += turn * Math.min(1, 12 * dt)
  const swing = walking ? Math.sin(time * 15) * 0.7 : 0
  hero.legL.rotation.x = swing
  hero.legR.rotation.x = -swing
  hero.armL.rotation.x = -swing * 0.8
  const pk = (t - lastPunch) / 300 // 0..1 through the punch
  const jab = lastPunch && pk < 1 ? (pk < 0.3 ? pk / 0.3 : 1 - (pk - 0.3) / 0.7) : 0
  const rest = swing * 0.8 - (walking ? 0 : 0.5)
  hero.armR.rotation.x = rest + (-1.7 - rest) * jab
  hero.group.position.y = walking ? Math.abs(Math.sin(time * 15)) * 0.04 : 0
  if (jab) { // lean into the punch
    const [fx, fz] = HEADING_VEC[props.heading]!
    hero.group.position.x += fx * jab * 0.12
    hero.group.position.z += fz * jab * 0.12
  }
  hero.group.visible = !props.safe || Math.floor(t / 110) % 2 === 0
  hero.flame.scale.setScalar(0.85 + Math.sin(time * 23) * 0.12 + Math.sin(time * 37) * 0.08)
  heroLight.position.set(heroAt.x, 1.1, heroAt.z)
  heroLight.intensity = 0.6 + Math.sin(time * 19) * 0.15

  // phantoms
  const now = Date.now()
  phantoms.forEach((p, i) => {
    const o = props.ghosts[i]
    if (!o) { p.group.visible = false; return }
    p.group.visible = true
    const gt = new THREE.Vector3(o.x, 0, o.y)
    if (gt.distanceTo(p.at) > 3) p.at.copy(gt)
    else p.at.lerp(gt, Math.min(1, 7 * dt))
    const stunned = (o.stunUntil ?? 0) > now
    // knocked back by a punch: a quick hop plus a spin
    const hop = lastPunch ? Math.max(0, 1 - (t - lastPunch) / 350) : 0
    p.group.position.set(p.at.x, 0.1 + Math.sin(time * 3 + p.seed) * 0.06 + (stunned ? Math.sin(hop * Math.PI) * 0.35 : 0), p.at.z)
    if (stunned) p.group.rotation.y += dt * (6 + hop * 30)
    else p.group.rotation.y = Math.atan2(heroAt.x - p.at.x, heroAt.z - p.at.z)
    p.stars.rotation.y += dt * 5
    if (stunned !== p.stunned) { // only touch the materials when the state flips
      p.stunned = stunned
      p.stars.visible = stunned
      p.robe.color.copy(stunned ? STUN_ROBE : ROBE)
      p.robe.emissive.copy(stunned ? STUN_GLOW : GLOW)
      ;(p.pool.material as THREE.MeshBasicMaterial).color.copy(stunned ? STUN_POOL : POOL)
      p.aura.material.color.copy(stunned ? STUN_POOL : POOL)
    }
    ;(p.pool.material as THREE.MeshBasicMaterial).opacity = stunned ? 0.35 : 0.55 + Math.sin(time * 5 + p.seed) * 0.15
  })

  // items bob and turn; the exit glows red while sealed and gold once every key is found
  let vaultSeen = false
  for (const item of itemMeshes.values()) {
    if (item.spin) {
      item.spin.rotation.y += dt * (item.kind === 'K' ? 2.4 : 1.2)
      item.spin.position.y = (item.kind === 'C' ? 0.35 : 0.5) + Math.sin(time * 2.4 + item.group.position.x) * 0.05
    }
    if (item.kind === 'V') {
      vaultSeen = true
      const color = props.vaultReady ? '#ffc65a' : '#ff3048'
      for (const name of ['runes', 'portal', 'beacon']) {
        const o = item.group.getObjectByName(name) as THREE.Mesh | undefined
        if (!o) continue
        const mat = o.material as THREE.MeshBasicMaterial
        mat.color.set(color)
        if (name === 'runes') { mat.opacity = 0.55 + Math.sin(time * 3) * 0.3; o.rotation.z += dt * 0.6 }
        if (name === 'portal') mat.opacity = 0.35 + Math.sin(time * 2.5) * 0.15
        if (name === 'beacon') { // hidden while you stand on the exit, so the camera isn't inside the beam
          o.visible = heroAt.distanceTo(item.group.position) > 0.6
          mat.opacity = 0.16 + Math.sin(time * 2) * 0.06
        }
      }
      vaultLight.color.set(color)
      vaultLight.intensity = 3 + Math.sin(time * 3)
    }
  }
  if (!vaultSeen) vaultLight.intensity = 0
  const banner = world?.getObjectByName('banner') as THREE.Mesh | undefined
  if (banner) banner.rotation.y = Math.sin(time * 2.2) * 0.25

  // punch shockwave and screen shake
  const sp = (t - lastPunch) / 380
  const shockMat = shock.material as THREE.MeshBasicMaterial
  if (lastPunch && sp < 1) {
    shock.visible = true
    shock.position.set(heroAt.x, 0.06, heroAt.z)
    shock.scale.setScalar(1 + sp * 5.5)
    shockMat.opacity = 1 - sp
  } else shock.visible = false
  if (props.hurtAt !== lastHurt && props.hurtAt) { lastHurt = props.hurtAt; shakeUntil = t + 380; shakePower = 0.18 }

  // drifting pollen around the hero
  if (butterflies) {
    const p = butterflies.geometry.attributes.position as THREE.BufferAttribute
    for (let i = 0; i < p.count; i++) {
      p.setX(i, p.getX(i) + Math.sin(time * 0.7 + i) * dt * 0.25)
      p.setY(i, p.getY(i) + Math.cos(time * 0.9 + i * 1.3) * dt * 0.12)
    }
    p.needsUpdate = true
    butterflies.position.set(heroAt.x, 0, heroAt.z)
  }

  // camera
  let yawGap = yawOf(props.heading) - camYaw
  yawGap = Math.atan2(Math.sin(yawGap), Math.cos(yawGap))
  camYaw += yawGap * Math.min(1, 7 * dt)
  camRoom = roomBehind()
  const [wantDist, wantHeight] = camRoom >= 2 ? [2.4, 1.95] : camRoom === 1 ? [1.3, 2.75] : [0.85, 4.3]
  camDist += (wantDist - camDist) * Math.min(1, 6 * dt)
  camHeight += (wantHeight - camHeight) * Math.min(1, 6 * dt)
  const look = LOOKS[builtView]
  const overview = props.torch || props.over
  const fog = scene.fog as THREE.Fog
  fog.near += ((overview ? 40 : look.fogNear) - fog.near) * Math.min(1, 2 * dt)
  fog.far += ((overview ? 80 : look.fogFar) - fog.far) * Math.min(1, 2 * dt)
  const want = cameraTarget()
  const speed = overview ? 2.5 : builtView === 'hedge' ? 9 : 5
  camAt.lerp(want.at, Math.min(1, speed * dt))
  camLook.lerp(want.look, Math.min(1, speed * dt))
  camera.position.copy(camAt)
  if (t < shakeUntil) { camera.position.x += (Math.random() - 0.5) * shakePower; camera.position.y += (Math.random() - 0.5) * shakePower }
  camera.lookAt(camLook)

  // the sun's shadow area follows the hero (or covers the whole maze in the overview)
  const c = overview ? new THREE.Vector3((props.size - 1) / 2, 0, (props.size - 1) / 2) : heroAt
  sun.position.set(c.x + 6, 14, c.z + 4)
  sun.target.position.copy(c)
  const span = overview ? props.size * 0.8 : 10
  if (sun.shadow.camera.right !== span) {
    Object.assign(sun.shadow.camera, { left: -span, right: span, top: span, bottom: -span })
    sun.shadow.camera.updateProjectionMatrix()
  }

  renderer.render(scene, camera)
}

function resize() {
  if (!renderer || !host.value) return
  const w = host.value.clientWidth
  const h = host.value.clientHeight
  if (!w || !h) return
  renderer.setSize(w, h, false)
  camera.aspect = w / h
  // a narrow screen gets a wider lens so the maze is not cut off at the sides
  camera.fov = w / h < 0.8 ? 58 : w / h < 1.2 ? 50 : 44
  camera.updateProjectionMatrix()
}

onMounted(() => {
  try {
    renderer = new THREE.WebGLRenderer({ antialias: !lite, powerPreference: 'high-performance' })
  } catch {
    noGl.value = true
    return
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, lite ? 1.5 : 2))
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = lite ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap
  host.value!.appendChild(renderer.domElement)

  scene = new THREE.Scene()
  camera = new THREE.PerspectiveCamera(44, 1.5, 0.1, 120)
  hemi = new THREE.HemisphereLight('#d4ebff', '#5d7d36', 1.1)
  sun = new THREE.DirectionalLight('#fff0cf', 2.7)
  sun.castShadow = true
  sun.shadow.mapSize.set(lite ? 1024 : 2048, lite ? 1024 : 2048)
  Object.assign(sun.shadow.camera, { left: -10, right: 10, top: 10, bottom: -10, near: 1, far: 50 })
  sun.shadow.bias = -0.0008
  sun.shadow.normalBias = 0.03
  heroLight = new THREE.PointLight('#ffae5c', 1.6, 3, 1.5)
  vaultLight = new THREE.PointLight('#ff3048', 0, 4, 1.3)
  scene.add(hemi, sun, sun.target, heroLight, vaultLight)

  shock = new THREE.Mesh(new THREE.RingGeometry(0.28, 0.4, 48),
    new THREE.MeshBasicMaterial({ color: '#ffd27a', transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }))
  shock.rotation.x = -Math.PI / 2
  shock.visible = false
  scene.add(shock)

  resize()
  buildWorld()
  ro = new ResizeObserver(resize)
  ro.observe(host.value!)
  lastT = performance.now()
  frame()
})

// a new maze, a different avatar or the other view: rebuild the scenery (game state is untouched)
watch(() => [props.grid.join(''), props.avatar, props.view], () => { if (renderer) buildWorld() })
watch(() => props.ghosts.length, (n) => { if (renderer && n !== phantoms.length) buildWorld() })

onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  ro?.disconnect()
  clearWorld()
  ;(scene?.background as THREE.Texture | null)?.dispose?.()
  renderer?.dispose()
  renderer?.domElement.remove()
  renderer = null
})
</script>

<template>
  <div ref="host" class="scene">
    <p v-if="noGl" class="nogl">Your browser can't show 3D graphics (WebGL is off).</p>
  </div>
</template>

<style scoped>
.scene { position: absolute; inset: 0; }
.scene :deep(canvas) { display: block; width: 100% !important; height: 100% !important; }
.nogl { position: absolute; inset: 0; display: grid; place-items: center; padding: 24px; text-align: center; color: var(--muted); }
</style>
