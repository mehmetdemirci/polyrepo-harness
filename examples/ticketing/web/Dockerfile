# Build the SPA and the server, and run the server tests.
FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm test

# Production dependencies only (express); React and the toolchain are build-time only.
FROM node:26-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund

FROM node:26-alpine
ENV NODE_ENV=production \
    PORT=3000 \
    APP_ENV=dev
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY package.json ./
COPY --from=build /app/dist ./dist
COPY --from=build /app/server/dist ./server/dist
COPY server/config ./server/config
RUN rm -f server/dist/*.test.js
USER node
EXPOSE 3000
CMD ["node", "server/dist/server.js"]
