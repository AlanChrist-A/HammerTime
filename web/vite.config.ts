// WHAT: settings for Vite (the dev server and builder) and Vitest (the test runner).
// WHY: the proxy lets the site call the local API at /api without browser cross-site errors.
import { defineConfig } from 'vitest/config' // Vite's config helper, with Vitest's "test" settings added.
import react from '@vitejs/plugin-react' // Lets Vite understand React's JSX.
import tailwindcss from '@tailwindcss/vite' // Builds the Tailwind CSS classes we use.

import { cloudflare } from '@cloudflare/vite-plugin' // Builds the site in the shape Cloudflare expects (added for `npm run deploy`).

export default defineConfig({ // The whole configuration.
  plugins: [react(), tailwindcss(), cloudflare()], // Turn all three plugins on.
  server: { // Settings for `npm run dev` only.
    proxy: { // Requests to /api go to the Python API instead.
      '/api': { // Every path starting with /api...
        target: 'http://127.0.0.1:8000', // ...is sent to `hammer serve`...
        ws: true, // ...including the replay WebSocket...
        rewrite: (path) => path.replace(/^\/api/, ''), // ...with /api removed (the API has no /api prefix).
      },
    },
  },
  test: { environment: 'node' }, // Vitest: our tests are plain logic, so no browser is needed.
})
