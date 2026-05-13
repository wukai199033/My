# Youzan Client Export - Deploy Guide

## Requirements

- Node.js: 18.x (recommended) or 20.x
- npm: 9+

## Install Dependencies

```bash
npm install
```

## Build H5

```bash
npm run build:h5
```

Build output directory:

- `dist/build/h5`

## Build Mini Program (WeChat)

1. Open this project with HBuilderX
2. Select: Release -> WeChat Mini Program
3. Follow HBuilderX prompts to finish release

## Change API Base URL

Edit:

- `src/config/api.js`

Example:

```js
export const BASE_URL = "https://api.your-store.com/api";
export default BASE_URL;
```

## Nginx Reverse Proxy Example (H5)

If you deploy H5 static assets to `https://h5.your-store.com`, and your backend is `http://127.0.0.1:8000`:

```nginx
server {
  listen 80;
  server_name h5.your-store.com;

  root /var/www/youzan-client/dist/build/h5;
  index index.html;

  location / {
    try_files $uri $uri/ /index.html;
  }

  location /api/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }

  location /ws/ {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
  }
}
```

Notes:

- If `BASE_URL` already points to a full remote API domain, you do NOT need Nginx proxy for `/api`.
- Ensure backend CORS allows your H5 domain, or use same-domain proxy.
