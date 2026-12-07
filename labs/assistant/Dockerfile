FROM node:22-bookworm-slim
WORKDIR /lab
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --no-audit --no-fund
COPY *.mjs ./
COPY public/ ./public/
USER node
EXPOSE 18103
CMD ["node", "server.mjs"]
