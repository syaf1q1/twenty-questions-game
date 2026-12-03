<script setup lang="ts">
definePageMeta({ middleware: 'guest' })
const { register } = useAuth()
const form = reactive({ email: '', username: '', password: '', confirm: '' })
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = ''
  if (form.password !== form.confirm) {
    error.value = 'The two passwords do not match.'
    return
  }
  busy.value = true
  try {
    await register(form.email, form.username, form.password)
    await navigateTo('/play')
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="card auth">
    <h1>Create your account</h1>
    <p class="sub">You'll get your own player ID that nobody else has.</p>
    <form @submit.prevent="submit">
      <label for="email">Email</label>
      <input id="email" v-model="form.email" type="email" autocomplete="email" required>
      <label for="username">Username</label>
      <input id="username" v-model="form.username" autocomplete="nickname" required minlength="3" maxlength="20" pattern="[A-Za-z0-9_]+">
      <div class="hint-text">3-20 letters, numbers or underscores. You can change it later.</div>
      <label for="password">Password</label>
      <PasswordInput id="password" v-model="form.password" autocomplete="new-password" required minlength="8" />
      <div class="hint-text">At least 8 characters, with a letter and a number.</div>
      <label for="confirm">Confirm password</label>
      <PasswordInput id="confirm" v-model="form.confirm" autocomplete="new-password" required />
      <button class="btn block" :disabled="busy">{{ busy ? 'Creating…' : 'Create account' }}</button>
    </form>
    <div v-if="error" class="alert error">{{ error }}</div>
    <div class="links">
      <span />
      <NuxtLink to="/login">I already have an account</NuxtLink>
    </div>
  </div>
</template>
