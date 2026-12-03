<script setup lang="ts">
const { user, logout, fetchMe } = useAuth()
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
  </div>
</template>
