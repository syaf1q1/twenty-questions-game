// Nuxt 4 config. The browser talks to /api/* on the Nuxt server, which forwards
// it to the FastAPI backend (no CORS setup needed in development).
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  ssr: false, // single-page app: auth token lives in the browser
  css: ['~/assets/main.css'],
  app: {
    head: {
      title: 'Twenty Questions · A game of deduction',
      meta: [{ name: 'viewport', content: 'width=device-width, initial-scale=1' }],
      link: [
        { rel: 'icon', href: '/favicon.svg', type: 'image/svg+xml' },
        // display serif (headings), engraved capitals (labels), clean sans (body), mono (player IDs)
        { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
        { rel: 'preconnect', href: 'https://fonts.gstatic.com', crossorigin: '' },
        { rel: 'stylesheet', href: 'https://fonts.googleapis.com/css2?family=Cinzel:wght@500;600&family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap' },
      ],
      // Set the saved light/dark theme before the page paints, so it never flashes the wrong colours.
      script: [{
        tagPosition: 'head',
        innerHTML: `try{var t=localStorage.getItem('tq_theme');if(t!=='light'&&t!=='dark')t=matchMedia('(prefers-color-scheme: light)').matches?'light':'dark';document.documentElement.dataset.theme=t}catch(e){}`,
      }],
    },
  },
  runtimeConfig: {
    public: { apiBase: '/api' },
  },
  routeRules: {
    '/api/**': { proxy: `${process.env.BACKEND_URL || 'http://127.0.0.1:8000'}/api/**` },
  },
})
