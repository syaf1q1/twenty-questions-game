<script setup lang="ts">
// Easy mode help: the first letter, the length and every possible answer.
// Clicking an answer emits `pick` so the page can fill in a guess.
export interface Helpers { first_letter: string; length: number; words: number; choices: string[] }
defineProps<{ helpers: Helpers; disabled?: boolean; dark?: boolean }>()
const emit = defineEmits<{ pick: [string] }>()
</script>

<template>
  <div class="helper" :class="{ dark }">
    <div class="title">🌱 Beginner help</div>
    <div class="facts">
      <span>Starts with <b>{{ helpers.first_letter }}</b></span>
      <span><b>{{ helpers.length }}</b> letters<template v-if="helpers.words > 1"> ({{ helpers.words }} words)</template></span>
    </div>
    <div class="label">It is one of these:</div>
    <div class="chips">
      <button v-for="c in helpers.choices" :key="c" type="button" class="chip" :disabled="disabled" @click="emit('pick', c)">{{ c }}</button>
    </div>
  </div>
</template>

<style scoped>
.helper { display: grid; gap: 8px; }
.title { font-weight: 700; color: var(--good); font-size: 0.9rem; }
.facts { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 0.88rem; }
.facts b { color: var(--gold); font-family: var(--font-mono); }
.label { font-size: 0.78rem; color: var(--muted); }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  padding: 5px 11px; border-radius: 999px; border: 1px solid color-mix(in srgb, var(--good) 55%, transparent);
  background: color-mix(in srgb, var(--good) 12%, transparent); color: var(--text); font: inherit; font-size: 0.85rem;
  text-transform: capitalize; cursor: pointer;
}
.chip:hover:not(:disabled) { background: color-mix(in srgb, var(--good) 24%, transparent); }
.chip:disabled { opacity: 0.6; cursor: default; }
.dark, .dark .chip { color: #f3ead8; }
.dark .label { color: rgba(243, 234, 216, 0.6); }
</style>
