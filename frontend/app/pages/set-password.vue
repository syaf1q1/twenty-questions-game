<script setup lang="ts">
// After logging in with an e-mailed temporary password, the player must choose a new password here.
definePageMeta({ middleware: 'auth' })
const { api, user } = useAuth()
const form = reactive({ password: '', confirm: '' })
const error = ref('')
const busy = ref(false)

onMounted(() => { if (user.value && !user.value.must_change_password) navigateTo('/profile') })

async function submit() {
  error.value = ''
  if (form.password !== form.confirm) {
    error.value = 'The two passwords do not match.'
    return
  }
  busy.value = true
  try {
    user.value = await api<NonNullable<typeof user.value>>('/me/new-password', { method: 'POST', body: { new_password: form.password } })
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
    <h1>Choose a new password</h1>
    <p class="sub">You logged in with a temporary password. Pick a new one to keep playing.</p>
    <form @submit.prevent="submit">
      <label for="password">New password</label>
      <PasswordInput id="password" v-model="form.password" autocomplete="new-password" required minlength="8" />
      <div class="hint-text">At least 8 characters, with a letter and a number.</div>
      <label for="confirm">Confirm new password</label>
      <PasswordInput id="confirm" v-model="form.confirm" autocomplete="new-password" required />
      <button class="btn block" :disabled="busy">{{ busy ? 'Saving…' : 'Save new password' }}</button>
    </form>
    <div v-if="error" class="alert error">{{ error }}</div>
  </div>
</template>
