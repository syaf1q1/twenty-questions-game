// Pages with `definePageMeta({ middleware: 'auth' })` need a logged-in player.
export default defineNuxtRouteMiddleware(async (to) => {
  const { fetchMe } = useAuth()
  const user = await fetchMe()
  if (!user) return navigateTo({ path: '/login', query: { next: to.fullPath } })
  // logged in with a temporary password: choose a new one before anything else
  if (user.must_change_password && to.path !== '/set-password') return navigateTo('/set-password')
})
