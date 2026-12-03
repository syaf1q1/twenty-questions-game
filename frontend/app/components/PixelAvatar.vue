<script setup lang="ts">
// Draws one of the pixel-art avatars as crisp SVG squares on a coloured tile.
const props = withDefaults(defineProps<{ id?: string | null; size?: number; bob?: boolean; bare?: boolean }>(), {
  id: 'runner', size: 32, bob: false, bare: false,
})

const avatar = computed(() => AVATAR_BY_ID[props.id ?? ''] ?? AVATAR_BY_ID.runner!)
const pixels = computed(() => {
  const out: { x: number; y: number; fill: string }[] = []
  avatar.value.grid.forEach((row, y) => {
    [...row].forEach((ch, x) => {
      if (ch !== '.') out.push({ x, y, fill: avatar.value.palette[ch] ?? '#000' })
    })
  })
  return out
})
</script>

<template>
  <span
    class="pixel-avatar" :class="{ bob, bare }" role="img" :aria-label="`${avatar.name} avatar`"
    :style="{ width: `${size}px`, height: `${size}px`, background: bare ? 'transparent' : avatar.tile }"
  >
    <svg viewBox="-1 -1 14 14" shape-rendering="crispEdges" aria-hidden="true">
      <rect v-for="(p, i) in pixels" :key="i" :x="p.x" :y="p.y" width="1" height="1" :fill="p.fill" />
    </svg>
  </span>
</template>

<style scoped>
.pixel-avatar {
  display: inline-grid; place-items: center; flex: none; border-radius: 22%;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08); overflow: hidden; vertical-align: middle;
}
svg { width: 100%; height: 100%; image-rendering: pixelated; }
.bare { box-shadow: none; border-radius: 0; }
.bob svg { animation: bob 1s steps(2) infinite; }
@keyframes bob { 50% { transform: translateY(-4%); } }
@media (prefers-reduced-motion: reduce) { .bob svg { animation: none; } }
</style>
