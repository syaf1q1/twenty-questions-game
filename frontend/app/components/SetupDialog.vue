<script setup lang="ts">
// First-run Settings pop-up: the player's own OpenAI key (required) and an optional e-mail account
// for "Forgot password". Opens before the login page on first run, and from the Settings button later.
const { status, open, notice, load } = useSetup()

const key = ref('')
const model = ref('')
const showAdvanced = ref(false)
const keyOk = ref(false)
const keyMsg = ref('')
const keyErr = ref('')
const email = ref('')
const appPassword = ref('')
const otherProvider = ref(false)
const host = ref('')
const port = ref<number | null>(null)
const mailMsg = ref('')
const mailErr = ref('')
const error = ref('')
const busy = ref('')

const KNOWN: Record<string, string> = {
  'gmail.com': 'Gmail', 'googlemail.com': 'Gmail', 'outlook.com': 'Outlook', 'hotmail.com': 'Outlook',
  'live.com': 'Outlook', 'msn.com': 'Outlook', 'yahoo.com': 'Yahoo', 'ymail.com': 'Yahoo',
}
const provider = computed(() => KNOWN[email.value.split('@')[1]?.trim().toLowerCase() ?? ''] ?? '')
const needServer = computed(() => !!email.value.includes('@') && !provider.value)
const firstRun = computed(() => !status.value?.configured)
// a saved key can be kept: then Save works without testing again
const canSave = computed(() => keyOk.value || (!!status.value?.configured && !key.value.trim()))

watch(open, (v) => {
  if (!v) return
  key.value = ''
  keyOk.value = false
  keyMsg.value = keyErr.value = mailMsg.value = mailErr.value = error.value = ''
  model.value = status.value?.model || 'gpt-4o-mini'
  email.value = status.value?.email || ''
  appPassword.value = ''
  otherProvider.value = false
}, { immediate: true })
watch(key, () => { keyOk.value = false; keyMsg.value = keyErr.value = '' })

function msg(err: unknown) { return errorMessage(err) }

async function testKey() {
  busy.value = 'key'
  keyMsg.value = keyErr.value = ''
  try {
    const r = await $fetch<{ message: string }>('/api/setup/test-key', { method: 'POST', body: { key: key.value.trim(), model: model.value.trim() } })
    keyOk.value = true
    keyMsg.value = r.message
  } catch (err) {
    keyOk.value = false
    keyErr.value = msg(err)
  } finally { busy.value = '' }
}

function mailBody() {
  return { address: email.value.trim(), password: appPassword.value, host: (otherProvider.value || needServer.value) ? host.value.trim() : '', port: port.value || 0 }
}

async function testEmail() {
  busy.value = 'mail'
  mailMsg.value = mailErr.value = ''
  try {
    const r = await $fetch<{ message: string }>('/api/setup/test-email', { method: 'POST', body: mailBody() })
    mailMsg.value = r.message
  } catch (err) {
    mailErr.value = msg(err)
  } finally { busy.value = '' }
}

async function save(skipEmail: boolean) {
  busy.value = 'save'
  error.value = ''
  try {
    const m = mailBody()
    status.value = await $fetch('/api/setup/save', {
      method: 'POST',
      body: { key: key.value.trim(), model: model.value.trim(), skip_email: skipEmail,
              email: skipEmail ? '' : m.address, password: skipEmail ? '' : m.password, host: m.host, port: m.port },
    })
    notice.value = ''
    open.value = false
  } catch (err) {
    error.value = msg(err)
  } finally { busy.value = '' }
}

function close() { if (!firstRun.value) open.value = false }
onMounted(load)
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="setup-backdrop" @keydown.esc="close">
      <div class="card setup" role="dialog" aria-modal="true" aria-labelledby="setup-title">
        <button v-if="!firstRun" class="x" type="button" aria-label="Close settings" @click="close">×</button>
        <h1 id="setup-title">{{ firstRun ? 'Welcome! One quick setup' : 'Settings' }}</h1>
        <p class="sub">The game's host is an AI. It runs on <b>your own</b> OpenAI key, and OpenAI charges your account (less than a tenth of a US cent per game).</p>
        <div v-if="notice" class="alert error">{{ notice }}</div>

        <label for="setup-key">OpenAI API key <span class="req">required</span></label>
        <PasswordInput id="setup-key" v-model="key" autocomplete="off" spellcheck="false"
                       :placeholder="status?.key_hint ? `Saved key ${status.key_hint} (paste a new one to change it)` : 'sk-…'" />
        <div class="row">
          <a href="https://platform.openai.com/api-keys" target="_blank" rel="noopener">Where do I get a key?</a>
          <button class="btn ghost small" type="button" :disabled="busy !== '' || (!key.trim() && !status?.configured)" @click="testKey">
            {{ busy === 'key' ? 'Testing…' : 'Test key' }}
          </button>
        </div>
        <div v-if="keyMsg" class="alert ok">✓ {{ keyMsg }}</div>
        <div v-if="keyErr" class="alert error">{{ keyErr }}</div>

        <button class="link" type="button" @click="showAdvanced = !showAdvanced">{{ showAdvanced ? '▾' : '▸' }} Advanced</button>
        <div v-if="showAdvanced">
          <label for="setup-model">Model</label>
          <input id="setup-model" v-model="model" placeholder="gpt-4o-mini" @input="keyOk = false">
        </div>

        <h2>Email <span class="opt">optional</span></h2>
        <p class="hint-text">Only needed if you want <b>Forgot password</b> to work: the game e-mails a temporary password from this address.
          Without an email, a forgotten password cannot be recovered.</p>
        <label for="setup-email">Email address</label>
        <input id="setup-email" v-model="email" type="email" autocomplete="email" placeholder="you@gmail.com">
        <label for="setup-app">Email app password</label>
        <PasswordInput id="setup-app" v-model="appPassword" autocomplete="off"
                       :placeholder="status?.email ? 'Saved (type a new one to change it)' : 'App password, not your normal password'" />
        <div class="hint-text">This is an <b>app password</b>, not your normal email password.
          Gmail: Google Account → Security → 2-Step Verification → App passwords.
          <template v-if="provider"> Mail server: {{ provider }} (guessed from the address).</template></div>
        <div v-if="otherProvider || needServer" class="server">
          <div><label for="setup-host">Mail server</label><input id="setup-host" v-model="host" placeholder="smtp.example.com"></div>
          <div><label for="setup-port">Port</label><input id="setup-port" v-model.number="port" type="number" placeholder="587"></div>
        </div>
        <div class="row">
          <button v-if="!needServer" class="link" type="button" @click="otherProvider = !otherProvider">{{ otherProvider ? 'Use the guessed server' : 'Other provider' }}</button>
          <span v-else />
          <button class="btn ghost small" type="button" :disabled="busy !== '' || !email.includes('@') || (!appPassword && !status?.email)" @click="testEmail">
            {{ busy === 'mail' ? 'Sending…' : 'Test email' }}
          </button>
        </div>
        <div v-if="mailMsg" class="alert ok">✓ {{ mailMsg }}</div>
        <div v-if="mailErr" class="alert error">{{ mailErr }}</div>

        <div v-if="error" class="alert error">{{ error }}</div>
        <div class="actions">
          <button class="btn ghost" type="button" :disabled="busy !== '' || !canSave" @click="save(true)">Skip email</button>
          <button class="btn" type="button" :disabled="busy !== '' || !canSave" @click="save(false)">{{ busy === 'save' ? 'Saving…' : 'Save and play' }}</button>
        </div>
        <p v-if="!canSave" class="hint-text">Press <b>Test key</b> first: Save unlocks when the key works.</p>
        <p class="hint-text">Saved only on this computer, in your own data folder. The key is never shown again in full.</p>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.setup-backdrop { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; padding: 16px; background: rgba(5, 5, 9, 0.75); backdrop-filter: blur(6px); overflow: auto; }
.setup { position: relative; width: min(520px, 100%); max-height: calc(100vh - 32px); overflow: auto; }
.setup h1 { margin: 0 0 6px; }
.setup h2 { font-size: 1.05rem; margin: 22px 0 4px; }
.req, .opt { font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.08em; margin-left: 6px; }
.req { color: var(--bad); }
.opt { color: var(--muted); }
.row { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 8px; font-size: 0.88rem; }
.small { padding: 6px 12px; font-size: 0.85rem; margin-top: 8px; }
.link { background: none; border: 0; color: var(--gold); font: inherit; font-size: 0.85rem; padding: 0; margin-top: 8px; cursor: pointer; }
.server { display: grid; grid-template-columns: 1fr 110px; gap: 10px; }
.actions { display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px; }
.x { position: absolute; top: 10px; right: 14px; background: none; border: 0; color: var(--muted); font-size: 1.6rem; cursor: pointer; }
</style>
