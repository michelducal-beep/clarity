FROM node:22-slim AS ui
WORKDIR /ui
COPY package*.json ./
RUN npm ci
COPY build.mjs index.html manifest.webmanifest icon-*.png sw.js ./
COPY src src
COPY backend/registry.json backend/registry.json
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/*.py backend/registry.json ./
COPY --from=ui /ui/dist /dist
USER 10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
