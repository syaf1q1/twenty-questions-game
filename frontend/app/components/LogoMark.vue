<script setup lang="ts">
// The game's emblem: a question mark inside a seal ring, drawn in candle-gold.
withDefaults(defineProps<{ size?: number }>(), { size: 30 })
</script>

<template>
  <svg class="logo-mark" :width="size" :height="size" viewBox="0 0 40 40" aria-hidden="true">
    <defs>
      <linearGradient id="lm-gold" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#f3dca6" />
        <stop offset="0.5" stop-color="#d9b56e" />
        <stop offset="1" stop-color="#a87a32" />
      </linearGradient>
    </defs>
    <circle cx="20" cy="20" r="18.5" fill="none" stroke="url(#lm-gold)" stroke-width="1.2" />
    <circle cx="20" cy="20" r="15" fill="none" stroke="url(#lm-gold)" stroke-width="0.6" stroke-dasharray="1.2 2.2" class="ring" />
    <path d="M15.2 15.4c0-3 2.2-4.9 5-4.9 2.9 0 4.9 1.8 4.9 4.3 0 2-1.1 3.1-2.6 4.1-1.3.9-1.9 1.6-1.9 3.1v.9"
          fill="none" stroke="url(#lm-gold)" stroke-width="2.1" stroke-linecap="round" />
    <circle cx="20.6" cy="28" r="1.5" fill="url(#lm-gold)" />
  </svg>
</template>

<style scoped>
.logo-mark { flex: none; filter: drop-shadow(0 0 6px rgba(217, 181, 110, 0.35)); }
.ring { transform-origin: 20px 20px; animation: turn 40s linear infinite; }
@keyframes turn { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .ring { animation: none; } }
</style>
