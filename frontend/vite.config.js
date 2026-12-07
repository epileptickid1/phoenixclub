import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// https://vitejs.dev/config/
export default defineConfig({
    plugins: [vue()],
    build: {
        // Product HTML is served by FastAPI, so keep the two entry URLs stable.
        cssCodeSplit: false,
        rollupOptions: {
            output: {
                entryFileNames: 'assets/shop.js',
                assetFileNames: asset => asset.names.some(name => name.endsWith('.css'))
                    ? 'assets/shop.css' : 'assets/[name]-[hash][extname]',
            },
        },
    },
    server: {
        host: '127.0.0.1',
        proxy: {
            '^/(?:api/|docs$|redoc$|openapi\\.json$|robots\\.txt$|sitemap(?:/|\\.xml$))': {
                target: 'http://127.0.0.1:8000',
                ws: true,
                changeOrigin: true,
                secure: false,
            },
            '/static': {
                target: 'http://127.0.0.1:8000',
                changeOrigin: true,
                secure: false,
            },
        },
    },
})
