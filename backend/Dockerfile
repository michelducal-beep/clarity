FROM node:22-slim AS ui
WORKDIR /ui
COPY package*.json ./
RUN npm ci
COPY build.mjs index.html manifest.webmanifest icon-*.png sw.js ./
COPY src src
COPY docs/design/comparisons/A.webp docs/design/comparisons/
COPY backend/*.json backend/*.tsv backend/
ARG CLARITY_REVISION
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/linux-py312.lock ./
RUN pip install --no-cache-dir -r requirements.txt -c linux-py312.lock
COPY backend/*.py backend/*.json backend/*.tsv ./
COPY backend/vendor ./vendor
COPY --from=ui /ui/dist /dist
USER 10001
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
