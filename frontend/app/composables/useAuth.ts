export interface User {
  id: number
  email: string
  username: string
  player_id: string
  avatar: string
  created_at: number
  must_change_password: boolean // logged in with an e-mailed temporary password
}

/** Turn a fetch error into a message a player can read. */
export function errorMessage(err: unknown): string {
  const e = err as { data?: { detail?: unknown }; statusCode?: number; message?: string }
  const detail = e?.data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Please fill in every field.'
  if (e?.statusCode === 502 || e?.statusCode === 503 || e?.statusCode === 500)
    return 'The game server is not responding. Is the backend running?'
  return e?.message || 'Something went wrong.'
}

export function useAuth() {
  const token = useCookie<string | null>('tq_token', { maxAge: 60 * 60 * 24 * 7, sameSite: 'lax' })
  const user = useState<User | null>('tq_user', () => null)
  const loaded = useState<boolean>('tq_user_loaded', () => false)

  /** $fetch to the backend with the session token attached. */
  async function api<T>(path: string, opts: Parameters<typeof $fetch>[1] = {}): Promise<T> {
    const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) }
    if (token.value) headers.Authorization = `Bearer ${token.value}`
    try {
      return (await $fetch(`/api${path}`, { ...opts, headers })) as T
    } catch (err: any) {
      // OpenAI refused the key (wrong, revoked, no credit): show why and open Settings again
      if (err?.statusCode === 424) useSetup().reopen(err?.data?.detail || 'Check your OpenAI key in Settings.')
      if (err?.statusCode === 401 && token.value && !path.startsWith('/auth/')) {
        token.value = null
        user.value = null
        await navigateTo('/login')
      }
      throw err
    }
  }

  async function fetchMe() {
    if (!token.value) {
      user.value = null
    } else if (!user.value) {
      try {
        user.value = await api<User>('/me')
      } catch (err: any) {
        // Only a 401 means the session is really gone. If the backend is just down or
        // restarting, keep the token so the player stays logged in once it's back.
        if (err?.statusCode === 401) token.value = null
        user.value = null
      }
    }
    loaded.value = true
    return user.value
  }

  function setSession(res: { token: string; user: User }) {
    token.value = res.token
    user.value = res.user
    loaded.value = true
  }

  async function login(login: string, password: string) {
    setSession(await api('/auth/login', { method: 'POST', body: { login, password } }))
  }

  async function register(email: string, username: string, password: string) {
    setSession(await api('/auth/register', { method: 'POST', body: { email, username, password } }))
  }

  async function logout() {
    try { await api('/auth/logout', { method: 'POST' }) } catch { /* already gone */ }
    token.value = null
    user.value = null
    await navigateTo('/login')
  }

  return { token, user, loaded, api, fetchMe, login, register, logout }
}
