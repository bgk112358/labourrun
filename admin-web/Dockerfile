# ---------- build ----------
FROM node:22-alpine AS build

ARG NPM_REGISTRY=https://registry.npmmirror.com
ARG VITE_TENCENT_MAP_KEY
ENV VITE_TENCENT_MAP_KEY=$VITE_TENCENT_MAP_KEY
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --registry=$NPM_REGISTRY

COPY . .
RUN npm run build

# ---------- runtime ----------
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 3308

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:3308/healthz || exit 1
