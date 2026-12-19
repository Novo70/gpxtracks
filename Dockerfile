FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir /data /backup && chown 10001:10001 /data /backup
COPY archive/ archive/
COPY --from=ui /ui/dist/ static/gpx/
COPY docs/BEDIENUNG.md static/gpx/Bedienung.txt
COPY CHANGELOG.md static/gpx/Versionen.txt
# Normalize NAS checkout permissions; /data and the optional /backup mount need runtime writes.
RUN chmod -R a+rX archive static && python -c "import archive.main, osmium"
USER 10001:10001
ENV GPX_DATA=/data PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","archive.main:app","--host","0.0.0.0","--port","8000"]
