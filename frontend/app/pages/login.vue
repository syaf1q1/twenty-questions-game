<script setup lang="ts">
const { status: setup } = useSetup()
definePageMeta({ middleware: 'guest' })
const route = useRoute()
const { login } = useAuth()
const form = reactive({ login: '', password: '' })
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  busy.value = true
  try {
    await login(form.login, form.password)
    await navigateTo((route.query.next as string) || '/play')
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="card auth">
    <h1>Welcome back</h1>
    <p class="sub">Log in to keep playing and climb the leaderboard.</p>
    <form @submit.prevent="submit">
      <label for="login">Email, username or player ID</label>
      <input id="login" v-model="form.login" autocomplete="username" required>
      <label for="password">Password</label>
      <PasswordInput id="password" v-model="form.password" autocomplete="current-password" required />
      <button class="btn block" :disabled="busy">{{ busy ? 'Logging in…' : 'Log in' }}</button>
    </form>
    <div v-if="route.query.reset" class="alert ok">Your password was reset. Log in with the new one.</div>
    <div v-if="error" class="alert error">{{ error }}</div>
    <div v-if="setup && !setup.password_reset" class="alert">Password reset is off. Add an email in Settings.</div>
    <div class="links">
      <NuxtLink v-if="!setup || setup.password_reset" to="/forgot-password">Forgot password?</NuxtLink>
      <NuxtLink to="/register">Create an account</NuxtLink>
    </div>
  </div>
</template>
