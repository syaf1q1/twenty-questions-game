<script setup lang="ts">
// Sun/moon switch: the moon turns into a sun (rays pop out) when switching to light mode.
const { theme, toggle } = useTheme()
const light = computed(() => theme.value === 'light')
</script>

<template>
  <button
    type="button" class="theme-toggle" :class="{ light }" :aria-label="light ? 'Switch to dark mode' : 'Switch to light mode'"
    :title="light ? 'Dark mode' : 'Light mode'" @click="toggle"
  >
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
      <mask id="moon-cut">
        <rect width="24" height="24" fill="white" />
        <circle class="cut" cx="17" cy="7" r="6" fill="black" />
      </mask>
      <circle class="body" cx="12" cy="12" r="6" mask="url(#moon-cut)" />
      <g class="rays">
        <line x1="12" y1="1.5" x2="12" y2="3.5" /><line x1="12" y1="20.5" x2="12" y2="22.5" />
        <line x1="1.5" y1="12" x2="3.5" y2="12" /><line x1="20.5" y1="12" x2="22.5" y2="12" />
        <line x1="4.6" y1="4.6" x2="6" y2="6" /><line x1="18" y1="18" x2="19.4" y2="19.4" />
        <line x1="4.6" y1="19.4" x2="6" y2="18" /><line x1="18" y1="6" x2="19.4" y2="4.6" />
      </g>
    </svg>
  </button>
</template>

<style scoped>
.theme-toggle {
  width: 38px; height: 38px; display: grid; place-items: center; border-radius: 10px;
  border: 1px solid var(--line); background: transparent; color: var(--text); cursor: pointer;
  transition: background 0.2s, border-color 0.2s;
}
.theme-toggle:hover { background: var(--hover); border-color: var(--brand); }
.theme-toggle:focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }

svg { overflow: visible; transition: transform 0.5s cubic-bezier(.2, 1.4, .4, 1); }
.body { fill: currentColor; transition: r 0.4s; }
.cut { transition: cx 0.4s, cy 0.4s; }
.rays { stroke: currentColor; stroke-width: 2; stroke-linecap: round; opacity: 0; transform: scale(0.4); transform-origin: 12px 12px; transition: opacity 0.3s, transform 0.4s; }

/* dark mode shows a moon; light mode slides the "bite" away and pops out sun rays */
.light { color: var(--warn); }
.light svg { transform: rotate(90deg); }
.light .body { r: 5; }
.light .cut { cx: 30; cy: -6; }
.light .rays { opacity: 1; transform: scale(1); }

@media (prefers-reduced-motion: reduce) {
  svg, .body, .cut, .rays { transition: none; }
}
</style>
