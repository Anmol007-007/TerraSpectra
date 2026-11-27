# Day 16 — FastAPI core, schemas, model service, endpoints; real API integration in UI (Week 4 start)

Goal: Running REST API serving models and scenes; frontend switched from mocks to live API.

**Branch:** `day/16-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. App core

- [x] **01** `feat(api): add FastAPI app factory`
- [x] **02** `feat(api): add settings dependency`
- [x] **03** `feat(api): add lifespan startup and shutdown`
- [x] **04** `feat(api): configure CORS`
- [x] **05** `feat(api): add request-id middleware`
- [x] **06** `feat(api): add request logging middleware`
- [x] **07** `feat(api): add global exception handlers`
- [x] **08** `feat(api): add health endpoint`
- [x] **09** `feat(api): add version endpoint`
- [x] **10** `feat(api): add OpenAPI metadata and tags`
- [x] **11** `feat(api): add uvicorn run script and make serve`
- [x] **12** `test(api): add health and version tests`

## B. Schemas

- [x] **13** `feat(api): add PredictRequest schema`
- [x] **14** `feat(api): add PredictResponse and Result schemas`
- [x] **15** `feat(api): add GeoJSON pydantic models`
- [x] **16** `feat(api): add JobStatus response schema`
- [x] **17** `feat(api): add error response schema`
- [x] **18** `feat(api): add pagination schema`
- [x] **19** `feat(api): add request validators`
- [x] **20** `test(api): add schema validation tests`

## C. Model service

- [x] **21** `feat(api): add ModelRegistry service`
- [x] **22** `feat(api): load checkpoint at startup`
- [x] **23** `feat(api): add device placement`
- [x] **24** `feat(api): add warmup inference`
- [x] **25** `feat(api): add thread-safe access lock`
- [x] **26** `feat(api): add singleton accessor dependency`
- [x] **27** `feat(api): add inference function wrapper`
- [x] **28** `feat(api): add fp16 inference option`
- [x] **29** `feat(api): add batch predict function`
- [x] **30** `test(api): add model service tests`

## D. Endpoints

- [x] **31** `feat(api): add GET /v1/models`
- [x] **32** `feat(api): add GET /v1/scenes`
- [x] **33** `feat(api): add GET /v1/scenes/{id}`
- [x] **34** `feat(api): add POST /v1/predict`
- [x] **35** `feat(api): add GET /v1/jobs/{id}`
- [x] **36** `feat(api): add GET /v1/jobs/{id}/result`
- [x] **37** `feat(api): add GET /v1/jobs/{id}/zones`
- [x] **38** `feat(api): add GET /v1/scenes/{id}/analytics`
- [x] **39** `feat(api): add POST /v1/scenes/upload`
- [x] **40** `test(api): add endpoint tests`

## E. Frontend API integration

- [x] **41** `feat(web): add real API client endpoints`
- [x] **42** `feat(web): add VITE_API_BASE_URL handling`
- [x] **43** `feat(web): make mocks opt-in via VITE_USE_MOCKS`
- [x] **44** `test(web): add MSW handlers matching API spec`
- [x] **45** `feat(web): add typed endpoint functions`
- [x] **46** `feat(web): add SceneSelector component`
- [x] **47** `feat(web): add ModelSelector component`
- [x] **48** `feat(web): add Run Prediction button`
- [x] **49** `feat(web): add job polling hook`
- [x] **50** `feat(web): add progress UI`
- [x] **51** `feat(web): add API error handling UX`
- [x] **52** `test(web): add API integration tests`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/16-work` into `main` with `--no-ff`.
