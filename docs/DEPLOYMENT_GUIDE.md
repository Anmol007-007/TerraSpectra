# TerraSpectra Deployment Guide

## 1. Docker Compose (CPU)

```bash
cp .env.example .env
docker compose up --build
```

- Web UI: `http://localhost:5173` (Nginx reverse-proxies `/v1/*`, `/health`, and `/metrics` to `api:8000`).
- FastAPI: `http://localhost:8000/docs`.

## 2. Docker Compose (CUDA GPU)

Requires NVIDIA Container Toolkit on the host:

```bash
docker compose --profile gpu up --build
```

`api-gpu` builds `docker/Dockerfile.api.cuda` with `TS_DEVICE=cuda` and exposes port `8001`.

## 3. Production Security Checklist

- Set `TS_API_KEY` to a strong secret token to enforce `X-API-Key` / `Authorization: Bearer` on `/v1/*`.
- Restrict `TS_CORS_ORIGINS` to your production dashboard origin(s).
- Tune `TS_RATE_LIMIT_RPM` (default `120`) and `TS_MAX_UPLOAD_MB` (default `500`).
- Scrape `/metrics` from an internal Prometheus server (Nginx restricts `/metrics` to private subnets).
