<script setup lang="ts">
const { user } = useAuth()

const rules = [
  { n: 'I', title: 'The clue', text: 'You are told only whether it is an animal, a food, an object or a place.' },
  { n: 'II', title: 'The questioning', text: 'Ask anything with a yes or no answer. The host never lies, but it never tells you more.' },
  { n: 'III', title: 'The lantern', text: 'After ten moves, one hint is yours to spend. Use it wisely.' },
  { n: 'IV', title: 'The reveal', text: 'Name the secret. The fewer questions you needed, the higher you rank.' },
]
</script>

<template>
  <section>
    <div class="hero">
      <span class="eyebrow">A game of deduction</span>
      <h1>Something is <span class="gold-text">hidden</span>.</h1>
      <p>Twenty questions stand between you and the truth. Ask carefully, listen closely, and name it before your questions run out.</p>
      <div v-if="user" class="hero-actions">
        <NuxtLink to="/play" class="btn">Begin a case</NuxtLink>
        <NuxtLink to="/maze" class="btn ghost">Enter the Mind Maze</NuxtLink>
      </div>
      <div v-else class="hero-actions">
        <NuxtLink to="/register" class="btn">Create an account</NuxtLink>
        <NuxtLink to="/login" class="btn ghost">Log in</NuxtLink>
      </div>
    </div>

    <div class="section-title"><span class="eyebrow">Two ways to play</span></div>
    <div class="modes">
      <NuxtLink :to="user ? '/play' : '/register'" class="card mode-card">
        <span class="step-num">Classic</span>
        <h3>The interrogation</h3>
        <p>Face the host across the table. Twenty questions, one hint, and a secret that will not give itself up.</p>
        <span class="go">Play classic →</span>
      </NuxtLink>
      <NuxtLink :to="user ? '/maze' : '/register'" class="card mode-card">
        <span class="step-num">New</span>
        <h3>The Mind Maze</h3>
        <p>The secret is locked in a vault, deep in a fogged labyrinth. Find the question stones, outrun the ghosts, beat the clock.</p>
        <span class="go">Enter the maze →</span>
      </NuxtLink>
    </div>

    <div class="section-title"><span class="eyebrow">The rules</span></div>
    <div class="steps">
      <div v-for="r in rules" :key="r.n" class="card">
        <span class="step-num">{{ r.n }}</span>
        <h3>{{ r.title }}</h3>
        <p>{{ r.text }}</p>
      </div>
    </div>
  </section>
</template>
