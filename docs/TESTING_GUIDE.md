# TerraSpectra Testing Guide

## 1. Python Backend Tests

Tests are organized under `tests/` with `pytest` markers defined in `pyproject.toml`:

- `unit`: Fast isolated unit tests (`pytest tests -m unit --no-cov` / `make test-fast`)
- `integration`: Multi-component pipeline tests (`synth -> preprocess -> infer`)
- `api`: FastAPI `TestClient` endpoint, caching, security, and metrics tests
- `slow`: Tests taking > 10s (excluded from `make test-fast`)

```bash
# Fast unit tests
make test-fast

# Full suite with coverage (85% gate)
make test

# Lint & strict typecheck
make lint
make typecheck
```

## 2. Frontend Unit & Integration Tests (Vitest)

```bash
cd web
npm test
npm run test:coverage
npm run typecheck
```

## 3. End-to-End Tests (Playwright)

Playwright configuration lives in `web/playwright.config.ts` and specs in `web/e2e/`:

```bash
cd web
npx playwright test
```
