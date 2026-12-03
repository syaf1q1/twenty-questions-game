<script setup lang="ts">
const { api } = useAuth()
const email = ref('')
const message = ref('')
const devPassword = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  error.value = message.value = devPassword.value = ''
  busy.value = true
  try {
    const res = await api<{ message: string; dev_temp_password?: string }>('/auth/forgot', {
      method: 'POST', body: { email: email.value },
    })
    message.value = res.message
    // only when the server has no Gmail account set up (development)
    if (res.dev_temp_password) devPassword.value = res.dev_temp_password
  } catch (err) {
    error.value = errorMessage(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="card auth">
    <h1>Forgot password</h1>
    <p class="sub">Enter your account email and we'll email you a temporary password.</p>
    <form @submit.prevent="submit">
      <label for="email">Email</label>
      <input id="email" v-model="email" type="email" autocomplete="email" required>
      <button class="btn block" :disabled="busy">{{ busy ? 'Sending…' : 'Email me a temporary password' }}</button>
    </form>
    <div v-if="message" class="alert ok">
      {{ message }}
      <div style="margin-top:8px">Check your inbox (and spam), then <NuxtLink to="/login">log in</NuxtLink> with it.
        You will choose a new password right after.</div>
      <div v-if="devPassword" style="margin-top:8px">
        <b>Dev mode (no Gmail set up):</b> your temporary password is <code>{{ devPassword }}</code>
      </div>
    </div>
    <div v-if="error" class="alert error">{{ error }}</div>
    <div class="links">
      <NuxtLink to="/login">Back to log in</NuxtLink>
    </div>
  </div>
</template>
