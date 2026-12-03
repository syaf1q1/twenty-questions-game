// Log-in / sign-up pages: send players who are already logged in to the game.
export default defineNuxtRouteMiddleware(async () => {
  const { fetchMe } = useAuth()
  if (await fetchMe()) return navigateTo('/play')
})
