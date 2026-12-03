<script setup lang="ts">
// Speaker button in the nav. Opens a small menu with two switches:
// sound effects (on by default), the background hum (off by default) and a volume slider.
const { enabled, ambience, level, play, setEnabled, setAmbience, setVolume } = useSound()
const open = ref(false)
const root = ref<HTMLElement | null>(null)

function onOutside(e: PointerEvent) {
  if (open.value && root.value && !root.value.contains(e.target as Node)) open.value = false
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') open.value = false
}
onMounted(() => { document.addEventListener('pointerdown', onOutside); document.addEventListener('keydown', onKey) })
onBeforeUnmount(() => { document.removeEventListener('pointerdown', onOutside); document.removeEventListener('keydown', onKey) })
</script>

<template>
  <div ref="root" class="sound">
    <button
      class="sound-btn" type="button" :aria-expanded="open" aria-haspopup="true"
      :aria-label="enabled ? 'Sound settings (sound on)' : 'Sound settings (muted)'" :title="enabled ? 'Sound on' : 'Muted'"
      @click="open = !open"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 9.5h3.2L12 5.5v13l-4.8-4H4z" />
        <g v-if="enabled" class="waves">
          <path d="M15.5 9a4 4 0 0 1 0 6" />
          <path d="M18 6.5a7.5 7.5 0 0 1 0 11" />
        </g>
        <g v-else><path d="M16 9.5l5 5M21 9.5l-5 5" /></g>
      </svg>
    </button>
    <Transition name="pop">
      <div v-if="open" class="sound-menu card" role="menu">
        <span class="sound-title">Sound</span>
        <label class="switch-row">
          <span>Sound effects</span>
          <input type="checkbox" role="switch" :checked="enabled" @change="setEnabled(($event.target as HTMLInputElement).checked)">
          <i aria-hidden="true" />
        </label>
        <label class="switch-row" :class="{ off: !enabled }">
          <span>Background hum</span>
          <input type="checkbox" role="switch" :checked="ambience" :disabled="!enabled" @change="setAmbience(($event.target as HTMLInputElement).checked)">
          <i aria-hidden="true" />
        </label>
        <label class="volume-row" :class="{ off: !enabled }">
          <span>Volume <b>{{ Math.round(level * 100) }}%</b></span>
          <input
            type="range" min="0.05" max="1" step="0.05" :value="level" :disabled="!enabled"
            :style="{ '--fill': `${level * 100}%` }"
            @input="setVolume(+($event.target as HTMLInputElement).value)" @change="play('send')"
          >
        </label>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.sound { position: relative; }
.sound-btn {
  width: 40px; height: 40px; border-radius: 10px; border: 1px solid var(--line); background: transparent;
  display: grid; place-items: center; cursor: pointer; color: var(--text); transition: border-color 0.2s, background 0.2s;
}
.sound-btn:hover { border-color: var(--gold); background: var(--hover); }
svg { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
svg > path { fill: currentColor; stroke: none; }
.waves path { animation: wave 1.6s ease-in-out infinite; }
.waves path:nth-child(2) { animation-delay: 0.2s; }
@keyframes wave { 50% { opacity: 0.35; } }

.sound-menu {
  position: absolute; right: 0; top: calc(100% + 10px); width: 230px; padding: 14px 16px; z-index: 20;
  display: flex; flex-direction: column; gap: 4px; background: var(--card-solid);
}
.sound-title { font-family: var(--font-label); font-size: 0.68rem; letter-spacing: 0.22em; text-transform: uppercase; color: var(--gold); margin-bottom: 4px; }
.switch-row {
  display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 0; padding: 8px 0; cursor: pointer;
  font-family: var(--font-body); text-transform: none; letter-spacing: 0; font-size: 0.92rem; font-weight: 500; color: var(--text);
}
.switch-row.off { opacity: 0.45; cursor: not-allowed; }
.switch-row input { position: absolute; opacity: 0; width: 0; height: 0; }
.switch-row i { width: 38px; height: 22px; border-radius: 999px; background: var(--bg-2); border: 1px solid var(--line-strong); position: relative; flex: none; transition: background 0.2s; }
.switch-row i::after { content: ''; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: var(--muted); transition: transform 0.2s, background 0.2s; }
.switch-row input:checked + i { background: rgba(217, 181, 110, 0.25); border-color: var(--gold); }
.switch-row input:checked + i::after { transform: translateX(16px); background: var(--gold); }
.switch-row input:focus-visible + i { outline: 2px solid var(--gold); outline-offset: 2px; }

.volume-row { display: flex; flex-direction: column; gap: 8px; margin: 0; padding: 8px 0 2px; font-family: var(--font-body); text-transform: none; letter-spacing: 0; font-size: 0.92rem; font-weight: 500; color: var(--text); }
.volume-row span { display: flex; justify-content: space-between; }
.volume-row b { font-family: var(--font-mono); font-weight: 500; font-size: 0.8rem; color: var(--gold); }
.volume-row.off { opacity: 0.45; }
.volume-row input { -webkit-appearance: none; appearance: none; width: 100%; height: 6px; border-radius: 999px; padding: 0; border: 1px solid var(--line-strong); cursor: pointer;
  background: linear-gradient(90deg, var(--gold) var(--fill), var(--bg-2) var(--fill)); }
.volume-row input:disabled { cursor: not-allowed; }
.volume-row input::-webkit-slider-thumb { -webkit-appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--gold); border: 2px solid var(--card-solid); box-shadow: 0 0 0 1px var(--gold); }
.volume-row input::-moz-range-thumb { width: 14px; height: 14px; border-radius: 50%; background: var(--gold); border: 2px solid var(--card-solid); }

.pop-enter-active, .pop-leave-active { transition: opacity 0.15s, transform 0.15s; }
.pop-enter-from, .pop-leave-to { opacity: 0; transform: translateY(-6px); }
@media (prefers-reduced-motion: reduce) { .waves path { animation: none; } }
</style>
