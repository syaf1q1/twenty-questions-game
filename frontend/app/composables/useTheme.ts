export type Theme = 'dark' | 'light'

const STORAGE_KEY = 'tq_theme'

/** Light/dark theme. Remembers the player's choice; first visit follows the computer's setting. */
export function useTheme() {
  const theme = useState<Theme>('tq_theme', () => {
    if (import.meta.server) return 'dark'
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'light' || saved === 'dark') return saved
    return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
  })

  function apply(t: Theme) {
    theme.value = t
    document.documentElement.dataset.theme = t
    localStorage.setItem(STORAGE_KEY, t)
  }

  const toggle = () => apply(theme.value === 'dark' ? 'light' : 'dark')

  return { theme, toggle, apply }
}
