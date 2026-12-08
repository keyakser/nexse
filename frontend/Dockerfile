# Build the SPA, then serve it (and proxy the API) with Caddy.
# Build context: repository root (needs locales/ and deploy/Caddyfile).
FROM node:22-bookworm-slim AS build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY locales /src/locales
COPY frontend /src/frontend
RUN npm run check && npm run build

FROM caddy:2
COPY --from=build /src/frontend/dist /srv
COPY deploy/Caddyfile /etc/caddy/Caddyfile
