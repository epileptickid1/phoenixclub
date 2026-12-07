FROM node:22-bookworm-slim AS assets
WORKDIR /lab
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY public/app.js ./public/app.js
RUN npm run build

FROM node:22-bookworm-slim
WORKDIR /lab
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --omit=dev --no-audit --no-fund
COPY *.mjs ./
COPY contracts/ ./contracts/
COPY public/ ./public/
COPY --from=assets /lab/dist ./dist/
USER node
EXPOSE 18104
CMD ["node", "server.mjs"]
