import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: {
    // Three.js core WebGLRenderer + InstancedMesh is ~520 kB minified (~130 kB gzip) in its own lazy-friendly vendor chunk
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      input: ['index.html', 'echo.html'],
      output: {
        manualChunks: {
          'three-controls': ['three/examples/jsm/controls/OrbitControls.js'],
          'three-vendor': ['three'],
          'react-vendor': ['react', 'react-dom', 'lucide-react'],
        },
      },
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://127.0.0.1:8765',
        ws: true,
      },
    },
  },
});
