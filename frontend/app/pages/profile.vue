<script setup lang="ts">
definePageMeta({ middleware: 'auth' })

interface GameRow { id: string; status: string; used: number; category: string; answer: string | null; score: number; created_at: number }
const { api, user } = useAuth()

const username = ref(user.value?.username ?? '')
const nameMsg = ref(''); const nameErr = ref(''); const nameBusy = ref(false)

const pw = reactive({ current: '', next: '', confirm: '' })
const pwMsg = ref(''); const pwErr = ref(''); const pwBusy = ref(false)

const games = ref<GameRow[]>([])

async function saveName() {
  nameMsg.value = nameErr.value = ''
  nameBusy.value = true
  try {
    user.value = await api('/me/username', { method: 'PATCH', body: { username: username.value } })
    nameMsg.value = 'Username saved.'
  } catch (err) {
    nameErr.value = errorMessage(err)
  } finally {
    nameBusy.value = false
  }
}

async function savePassword() {
  pwMsg.value = pwErr.value = ''
  if (pw.next !== pw.confirm) { pwErr.value = 'The new passwords do not match.'; return }
  pwBusy.value = true
  try {
    await api('/me/password', { method: 'POST', body: { current_password: pw.current, new_password: pw.next } })
    pwMsg.value = 'Password changed. Other devices have been logged out.'
    pw.current = pw.next = pw.confirm = ''
  } catch (err) {
    pwErr.value = errorMessage(err)
  } finally {
    pwBusy.value = false
  }
}

const avatarBusy = ref(false); const avatarMsg = ref(''); const avatarErr = ref('')
async function pickAvatar(id: string) {
  if (!user.value || id === user.value.avatar || avatarBusy.value) return
  avatarMsg.value = avatarErr.value = ''
  avatarBusy.value = true
  try {
    user.value = await api('/me/avatar', { method: 'PATCH', body: { avatar: id } })
    avatarMsg.value = `Avatar changed to ${AVATAR_BY_ID[id]?.name}.`
  } catch (err) {
    avatarErr.value = errorMessage(err)
  } finally {
    avatarBusy.value = false
  }
}

function when(t: number) { return new Date(t * 1000).toLocaleString() }

onMounted(async () => {
  try { games.value = (await api<{ games: GameRow[] }>('/games')).games } catch { /* shown empty */ }
})
</script>

<template>
  <div v-if="user">
    <div class="page-title profile-head">
      <PixelAvatar :id="user.avatar" :size="64" bob />
      <h1>Your profile</h1>
    </div>

    <div class="card" style="margin-bottom:20px">
      <h3 style="margin-top:0">Choose your avatar</h3>
      <div class="avatar-grid" role="radiogroup" aria-label="Avatar">
        <button
          v-for="a in AVATARS" :key="a.id" type="button" class="avatar-choice" role="radio"
          :class="{ selected: user.avatar === a.id }" :aria-checked="user.avatar === a.id"
          :disabled="avatarBusy" @click="pickAvatar(a.id)"
        >
          <PixelAvatar :id="a.id" :size="56" :bob="user.avatar === a.id" />
          <span>{{ a.name }}</span>
        </button>
      </div>
      <div v-if="avatarMsg" class="alert ok">{{ avatarMsg }}</div>
      <div v-if="avatarErr" class="alert error">{{ avatarErr }}</div>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3 style="margin-top:0">Account</h3>
        <div class="stat"><span>Player ID</span><span class="pill">{{ user.player_id }}</span></div>
        <div class="stat"><span>Email</span><b>{{ user.email }}</b></div>
        <div class="stat"><span>Joined</span><b>{{ new Date(user.created_at * 1000).toLocaleDateString() }}</b></div>
        <p class="hint-text">Your player ID is unique and never changes, even if you change your username.</p>

        <form @submit.prevent="saveName">
          <label for="username">Username</label>
          <input id="username" v-model="username" required minlength="3" maxlength="20" pattern="[A-Za-z0-9_]+">
          <button class="btn block" :disabled="nameBusy || username === user.username">Save username</button>
        </form>
        <div v-if="nameMsg" class="alert ok">{{ nameMsg }}</div>
        <div v-if="nameErr" class="alert error">{{ nameErr }}</div>
      </div>

      <div class="card">
        <h3 style="margin-top:0">Change password</h3>
        <form @submit.prevent="savePassword">
          <label for="current">Current password</label>
          <PasswordInput id="current" v-model="pw.current" autocomplete="current-password" required />
          <label for="next">New password</label>
          <PasswordInput id="next" v-model="pw.next" autocomplete="new-password" required minlength="8" />
          <label for="confirm">Confirm new password</label>
          <PasswordInput id="confirm" v-model="pw.confirm" autocomplete="new-password" required />
          <button class="btn block" :disabled="pwBusy">Change password</button>
        </form>
        <div v-if="pwMsg" class="alert ok">{{ pwMsg }}</div>
        <div v-if="pwErr" class="alert error">{{ pwErr }}</div>
      </div>
    </div>

    <div class="card" style="margin-top:20px">
      <h3 style="margin-top:0">Recent games</h3>
      <p v-if="!games.length" class="hint-text">No games yet. <NuxtLink to="/play">Start one!</NuxtLink></p>
      <div v-else class="table-wrap"><table>
        <thead><tr><th>Date</th><th>Category</th><th>Answer</th><th>Result</th><th class="num">Moves</th><th class="num">Points</th></tr></thead>
        <tbody>
          <tr v-for="g in games" :key="g.id">
            <td>{{ when(g.created_at) }}</td>
            <td style="text-transform:capitalize">{{ g.category }}</td>
            <td style="text-transform:capitalize">{{ g.answer ?? '?' }}</td>
            <td><span class="status" :class="g.status">{{ g.status }}</span></td>
            <td class="num">{{ g.used }}</td>
            <td class="num">{{ g.score }}</td>
          </tr>
        </tbody>
      </table></div>
    </div>
  </div>
</template>
