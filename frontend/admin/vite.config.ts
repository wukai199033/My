import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';

function getPackageName(id: string) {
  const normalizedId = id.replace(/\\/g, '/');
  const match = normalizedId.match(/node_modules\/(@[^/]+\/[^/]+|[^/]+)/);
  return match?.[1];
}

function sanitizeChunkName(name: string) {
  return name.replace('@', '').replace(/\//g, '-');
}

function resolveAntdChunk(normalizedId: string) {
  if (/(?:^|\/)antd\/(?:es|lib)\/(form|input|input-number|select|checkbox|radio|switch|date-picker|time-picker|picker|upload)\//.test(normalizedId)) {
    return 'antd-form';
  }
  if (/(?:^|\/)antd\/(?:es|lib)\/(table|list|descriptions|timeline|image|statistic)\//.test(normalizedId)) {
    return 'antd-data-display';
  }
  if (/(?:^|\/)antd\/(?:es|lib)\/(layout|menu|drawer|dropdown|tabs|breadcrumb)\//.test(normalizedId)) {
    return 'antd-shell';
  }
  if (/(?:^|\/)antd\/(?:es|lib)\/(modal|notification|message|alert|result|spin|skeleton|card|space|tag|typography|empty|button)\//.test(normalizedId)) {
    return 'antd-feedback';
  }
  return 'antd-core';
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');

  return {
    plugins: [react()],
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            const normalizedId = id.replace(/\\/g, '/');
            if (normalizedId.includes('/src/pages/PageEditorPage.tsx') || normalizedId.includes('/src/editor.tsx') || normalizedId.includes('/src/editorSchema.ts') || normalizedId.includes('/node_modules/qrcode.react/')) {
              return 'page-editor';
            }

            if (normalizedId.includes('/src/pages/DashboardPage.tsx') || normalizedId.includes('/src/pages/AfterSalesPage.tsx') || normalizedId.includes('/src/components/LazyAntdCharts.tsx')) {
              return 'page-analytics';
            }

            if (!id.includes('node_modules')) {
              return undefined;
            }

            const packageName = getPackageName(id);
            if (!packageName) {
              return 'vendor';
            }

            if (packageName === '@ant-design/charts' || packageName.startsWith('@antv/')) {
              return `charts-${sanitizeChunkName(packageName)}`;
            }

            if (packageName === '@measured/puck') {
              return 'puck-vendor';
            }

            if (normalizedId.includes('/node_modules/antd/')) {
              return resolveAntdChunk(normalizedId);
            }

            if (packageName === '@ant-design/icons') {
              return 'antd-icons';
            }

            if (packageName.startsWith('rc-') || packageName.startsWith('@rc-component/')) {
              return `antd-${sanitizeChunkName(packageName)}`;
            }

            if (packageName === '@tanstack/react-query' || packageName === 'axios' || packageName === 'zustand' || packageName === 'dayjs') {
              return 'data-vendor';
            }

            if (packageName === 'react' || packageName === 'react-dom' || packageName === 'react-router' || packageName === 'react-router-dom') {
              return 'react-vendor';
            }

            return 'vendor';
          },
        },
      },
    },
    server: {
      port: 5173,
      proxy: {
        '/api': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true,
        },
        '/uploads': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true,
        },
        '/ws': {
          target: env.VITE_API_PROXY_TARGET || 'http://localhost:8000',
          changeOrigin: true,
          ws: true,
        },
      },
    },
  };
});
