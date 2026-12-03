<script setup lang="ts">
// Easy / Medium / Hard switch. `notes` gives the one-line summary shown under each level.
// Used on the Start cover of both the classic game and the Mind Maze.
export type Level = 'easy' | 'medium' | 'hard'
const props = defineProps<{ modelValue: Level; notes: Record<Level, string>; disabled?: boolean; dark?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [Level] }>()
const LEVELS: { id: Level; label: string; icon: string }[] = [
  { id: 'easy', label: 'Easy', icon: '🌱' },
  { id: 'medium', label: 'Medium', icon: '⚔️' },
  { id: 'hard', label: 'Hard', icon: '🔥' },
]
</script>

<template>
  <div class="levels" :class="{ dark }" role="radiogroup" aria-label="Difficulty">
    <button
      v-for="l in LEVELS" :key="l.id" type="button" role="radio" class="level" :class="[l.id, { on: props.modelValue === l.id }]"
      :aria-checked="props.modelValue === l.id" :disabled="disabled" @click="emit('update:modelValue', l.id)"
    >
      <span class="name"><span aria-hidden="true">{{ l.icon }}</span> {{ l.label }}</span>
      <small>{{ notes[l.id] }}</small>
    </button>
  </div>
</template>

<style scoped>
.levels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; width: 100%; max-width: 460px; }
.level {
  display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 10px 8px; cursor: pointer;
  border: 1px solid var(--line-strong); border-radius: 12px; background: var(--hover); color: var(--text);
  font: inherit; transition: border-color 0.15s, background 0.15s, transform 0.15s;
}
.level:hover:not(:disabled) { transform: translateY(-1px); }
.level:disabled { opacity: 0.6; cursor: default; }
.level .name { font-weight: 700; font-size: 0.95rem; }
.level small { font-size: 0.72rem; line-height: 1.3; color: var(--muted); text-align: center; }
.level.on.easy { border-color: var(--good); background: color-mix(in srgb, var(--good) 16%, transparent); }
.level.on.medium { border-color: var(--gold); background: color-mix(in srgb, var(--gold) 16%, transparent); }
.level.on.hard { border-color: var(--bad); background: color-mix(in srgb, var(--bad) 16%, transparent); }
.dark .level { color: #f3ead8; background: rgba(255, 255, 255, 0.05); border-color: rgba(243, 234, 216, 0.25); }
.dark .level small { color: rgba(243, 234, 216, 0.65); }
@media (max-width: 420px) { .level small { display: none; } }
</style>
