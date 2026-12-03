<script setup lang="ts">
const route = useRoute()
const { api, token, user } = useAuth()
const form = reactive({ password: '', confirm: '' })
const error = ref('')
const busy = ref(false)
const resetToken = computed(() => (route.query.token as string) || '')

async function submit() {
  error.value = ''
  if (form.password !== form.confirm) {
    error.value = 'The two passwords do not match.'
    return
  }
  busy.value = true
  try {
    await api('/auth/reset', { method: 'POST', body: { token: resetToken.value, password: form.password } })
    token.value = null // every session is signed out after a reset
    user.value = null
    await navigateTo({ path: '/login', query: { reset: '1' } })
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="card auth">
    <h1>Choose a new password</h1>
    <p class="sub">The link works once and expires after 30 minutes.</p>
    <div v-if="!resetToken" class="alert error">
      This page needs a reset link. <NuxtLink to="/forgot-password">Ask for one here.</NuxtLink>
    </div>
    <form v-else @submit.prevent="submit">
      <label for="password">New password</label>
      <PasswordInput id="password" v-model="form.password" autocomplete="new-password" required minlength="8" />
      <div class="hint-text">At least 8 characters, with a letter and a number.</div>
      <label for="confirm">Confirm new password</label>
      <PasswordInput id="confirm" v-model="form.confirm" autocomplete="new-password" required />
      <button class="btn block" :disabled="busy">{{ busy ? 'Saving…' : 'Reset password' }}</button>
    </form>
    <div v-if="error" class="alert error">{{ error }}</div>
  </div>
</template>
