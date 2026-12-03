// The first-run Settings pop-up (OpenAI key, optional e-mail). The backend never sends the key back:
// only its last four characters (key_hint).
export interface SetupStatus {
  configured: boolean
  key_hint: string | null
  model: string
  email: string
  mail_host: string
  password_reset: boolean
  installed: boolean
}

export function useSetup() {
  const status = useState<SetupStatus | null>('tq_setup', () => null)
  const open = useState<boolean>('tq_setup_open', () => false)
  const notice = useState<string>('tq_setup_notice', () => '') // e.g. "OpenAI rejected your API key"

  /** Ask the backend whether a key is saved; open the pop-up on first run. */
  async function load() {
    try {
      status.value = await $fetch<SetupStatus>('/api/setup/status')
      if (!status.value.configured) open.value = true
    } catch { /* backend not up yet: the pages show their own errors */ }
    return status.value
  }

  /** Called when a move fails because OpenAI refused the key. */
  function reopen(message: string) {
    notice.value = message
    open.value = true
  }

  return { status, open, notice, load, reopen }
}
