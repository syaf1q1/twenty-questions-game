<script setup lang="ts">
// Password field with an animated eye button.
// Closed eye = hidden; click to open it (password shown). The pupil follows what you type.
defineOptions({ inheritAttrs: false }) // id, autocomplete, required... go on the <input>
const model = defineModel<string>({ default: '' })
const visible = ref(false)
const blinking = ref(false)

// pupil slides from left to right as the password gets longer, like it's reading along
const pupilX = computed(() => {
  const len = model.value.length
  return len ? Math.min(3.5, -3.5 + len * 0.6) : 0
})

function toggle() {
  blinking.value = true
  setTimeout(() => {
    visible.value = !visible.value
    blinking.value = false
  }, 140)
}
</script>

<template>
  <div class="pw">
    <input v-bind="$attrs" v-model="model" :type="visible ? 'text' : 'password'">
    <button
      type="button" class="eye" :class="{ open: visible, blinking }"
      :aria-label="visible ? 'Hide password' : 'Show password'" :aria-pressed="visible"
      :title="visible ? 'Hide password' : 'Show password'" @click="toggle"
    >
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
        <!-- open eye -->
        <g class="eye-open">
          <path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12Z" />
          <g :style="{ transform: `translateX(${pupilX}px)` }" class="pupil">
            <circle cx="12" cy="12" r="3.4" class="iris" />
            <circle cx="13.2" cy="10.8" r="0.9" class="shine" />
          </g>
        </g>
        <!-- closed eye with lashes -->
        <g class="eye-closed">
          <path d="M3 10.5s3.4 4.5 9 4.5 9-4.5 9-4.5" />
          <path d="M5.6 13.4 4 15.6M9.3 14.8l-.8 2.5M14.7 14.8l.8 2.5M18.4 13.4l1.6 2.2" />
        </g>
      </svg>
    </button>
  </div>
</template>

<style scoped>
.pw { position: relative; }
.pw input { padding-right: 46px; }
.eye {
  position: absolute; right: 6px; top: 50%; transform: translateY(-50%);
  width: 36px; height: 36px; display: grid; place-items: center;
  border: 0; border-radius: 8px; background: transparent; color: var(--muted); cursor: pointer;
  transition: color 0.15s, background 0.15s;
}
.eye:hover { color: var(--text); background: var(--hover); }
.eye:focus-visible { outline: 2px solid var(--brand); outline-offset: 1px; }
.eye.open { color: var(--brand-2); }

svg { fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; overflow: visible; }
.iris { fill: currentColor; stroke: none; }
.shine { fill: var(--bg-2); stroke: none; }
.pupil { transition: transform 0.2s ease-out; }

/* swap between the two drawings with a squash, like an eyelid */
.eye-open, .eye-closed { transform-origin: 12px 12px; transition: transform 0.14s ease, opacity 0.14s ease; }
.eye-open { transform: scaleY(0.1); opacity: 0; }
.eye-closed { transform: scaleY(1); opacity: 1; }
.eye.open .eye-open { transform: scaleY(1); opacity: 1; }
.eye.open .eye-closed { transform: scaleY(0.1); opacity: 0; }
.eye.blinking .eye-open, .eye.blinking .eye-closed { transform: scaleY(0.1); }

/* open eye looks around a little when you hover it */
.eye.open:hover .pupil { animation: look 1.6s ease-in-out infinite; }
@keyframes look { 25% { transform: translateX(-3px); } 75% { transform: translateX(3px); } }

@media (prefers-reduced-motion: reduce) {
  .pupil, .eye-open, .eye-closed { transition: none; }
  .eye.open:hover .pupil { animation: none; }
}
</style>
