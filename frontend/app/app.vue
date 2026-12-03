<script setup lang="ts">
const { user, logout, fetchMe } = useAuth()
const { open: setupOpen } = useSetup()
const { theme, apply } = useTheme()
const { install: installSound } = useSound()
const menuOpen = ref(false) // phone menu
const route = useRoute()
watch(() => route.fullPath, () => (menuOpen.value = false))
onMounted(() => {
  apply(theme.value) // make sure <html data-theme> matches the saved choice
  installSound() // audio starts after the first click/key (browser rule)
  fetchMe()
})
</script>

<template>
  <div>
    <AnimatedBackground />
    <nav class="nav">
      <div class="container">
        <NuxtLink to="/" class="logo"><LogoMark :size="30" /> Twenty Questions</NuxtLink>
        <div id="nav-menu" class="nav-links" :class="{ open: menuOpen }">
          <template v-if="user">
            <NuxtLink to="/play">Play</NuxtLink>
            <NuxtLink to="/maze">Maze</NuxtLink>
            <NuxtLink to="/leaderboard">Leaderboard</NuxtLink>
            <NuxtLink to="/profile">Profile</NuxtLink>
            <NuxtLink to="/profile" class="pill with-avatar" :title="`Player ID ${user.player_id}`">
              <PixelAvatar :id="user.avatar" :size="24" />{{ user.username }} · {{ user.player_id }}
            </NuxtLink>
            <button class="btn ghost" @click="logout">Log out</button>
          </template>
          <template v-else>
            <NuxtLink to="/leaderboard">Leaderboard</NuxtLink>
            <NuxtLink to="/login">Log in</NuxtLink>
            <NuxtLink to="/register" class="btn">Sign up</NuxtLink>
          </template>
        </div>
        <div class="nav-tools">
          <button class="icon-btn" type="button" title="Settings (OpenAI key, email)" aria-label="Settings" @click="setupOpen = true">
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" /></svg>
          </button>
          <SoundToggle />
          <ThemeToggle />
          <button
            class="menu-btn" :class="{ open: menuOpen }" type="button" aria-controls="nav-menu"
            :aria-expanded="menuOpen" :aria-label="menuOpen ? 'Close menu' : 'Open menu'" @click="menuOpen = !menuOpen"
          >
            <span /><span /><span />
          </button>
        </div>
      </div>
    </nav>
    <main class="container">
      <NuxtPage />
    </main>
    <SetupDialog />
  </div>
</template>
