// Nuxt 4 config. The browser talks to /api/* on the Nuxt server, which forwards
// it to the FastAPI backend (no CORS setup needed in development).
export default defineNuxtConfig({
  compatibilityDate: '2025-07-15',
  devtools: { enabled: false },
  ssr: false, // single-page app: auth token lives in the browser
  // `npm run generate` builds in its own folder, so it can run while `npm run dev` is running
  buildDir: process.argv.includes('generate') ? '.nuxt-generate' : '.nuxt',
  // Fonts are bundled with the game (no Google Fonts request), latin letters only to keep it small:
  // display serif (headings), engraved capitals (labels), clean sans (body), mono (player IDs)
  css: [
    '@fontsource/cinzel/latin-500.css', '@fontsource/cinzel/latin-600.css',
    '@fontsource/cormorant-garamond/latin-500.css', '@fontsource/cormorant-garamond/latin-600.css',
    '@fontsource/cormorant-garamond/latin-700.css', '@fontsource/cormorant-garamond/latin-500-italic.css',
    '@fontsource/inter/latin-400.css', '@fontsource/inter/latin-500.css', '@fontsource/inter/latin-600.css',
    '@fontsource/jetbrains-mono/latin-400.css', '@fontsource/jetbrains-mono/latin-500.css',
    '~/assets/main.css',
  ],
  app: {
    head: {
      title: 'Twenty Questions · A game of deduction',
      meta: [{ name: 'viewport', content: 'width=device-width, initial-scale=1' }],
      link: [
        { rel: 'icon', href: '/favicon.svg', type: 'image/svg+xml' },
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
