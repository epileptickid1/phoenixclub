FROM node:24-bookworm-slim AS assets
WORKDIR /studio
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.mjs ./
COPY src/ ./src/
RUN npm run build

FROM python:3.13-slim
WORKDIR /studio
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && mkdir /data \
    && chown 10001:10001 /data
COPY server/ ./server/
COPY --from=assets /studio/dist ./dist
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
