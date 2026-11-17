# SPA Vue · build com Node, servida por Nginx (M2 · ponto 8)

# ---------- build ----------
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json .npmrc ./
RUN npm ci --no-audit --no-fund

COPY . .
# Vazio = mesma origem: o Nginx serve a SPA e encaminha /api/ para o Django, por isso o
# cliente usa window.location.origin (ver src/api/client.ts) e não há CORS em produção.
ARG VITE_API_URL=
ENV VITE_API_URL=$VITE_API_URL
# O type-check corre no CI; aqui só o build de produção.
RUN npm run build-only

# ---------- runtime ----------
FROM nginx:1.27-alpine AS runtime
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
