import { defineConfig, externalizeDepsPlugin } from 'electron-vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import tailwindcss from 'tailwindcss';
import autoprefixer from 'autoprefixer';

export default defineConfig({
  main: {
    plugins: [externalizeDepsPlugin()],
    build: {
      rollupOptions: {
        input: path.resolve(__dirname, './electron/main/index.ts'),
      },
    },
    resolve: {
      alias: {
        '@main': path.resolve(__dirname, './electron/main'),
      },
    },
  },
  preload: {
    plugins: [externalizeDepsPlugin()],
    build: {
      rollupOptions: {
        input: path.resolve(__dirname, './electron/preload/index.ts'),
      },
    },
    resolve: {
      alias: {
        '@preload': path.resolve(__dirname, './electron/preload'),
      },
    },
  },
  renderer: {
    root: path.resolve(__dirname),
    plugins: [react()],
    build: {
      rollupOptions: {
        input: path.resolve(__dirname, './index.html'),
      },
    },
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    css: {
      postcss: {
        plugins: [
          tailwindcss,
          autoprefixer,
        ],
      },
    },
    server: {
      proxy: {
        '/api': {
          target: 'http://127.0.0.1:8765',
          changeOrigin: true,
        },
        '/static': {
          target: 'http://127.0.0.1:8765',
          changeOrigin: true,
        },
      },
    },
  },
});

