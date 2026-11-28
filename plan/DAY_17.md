# Day 17 — Tiling and stitching engine, GPU batching, correctness; timeline scaffold

Goal: Process massive rasters in tiles with seamless stitching; timeline slider foundation.

**Branch:** `day/17-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. Tiling engine

- [x] **01** `feat(inference): add TileSpec and tile grid generator`
- [x] **02** `feat(inference): add overlap configuration`
- [x] **03** `feat(inference): add edge tile reflection padding`
- [x] **04** `feat(inference): add windowed tile reader`
- [x] **05** `feat(inference): add tile index and ordering`
- [x] **06** `feat(inference): add tile batch builder`
- [x] **07** `feat(inference): add per-tile preprocessing`
- [x] **08** `feat(inference): add tile inference function`
- [x] **09** `feat(inference): add 2D Hann window weights`
- [x] **10** `feat(inference): add stitcher accumulators`
- [x] **11** `feat(inference): normalise by weight sum`
- [x] **12** `feat(inference): write stitched GeoTIFF output`
- [x] **13** `feat(inference): add memmap-backed stitcher for huge scenes`
- [x] **14** `test(inference): add tile grid tests`

## B. GPU batching

- [x] **15** `feat(inference): add dynamic batch size selection`
- [x] **16** `feat(inference): add OOM backoff with retry`
- [x] **17** `feat(inference): add pinned memory transfers`
- [x] **18** `feat(inference): add CUDA stream overlap option`
- [x] **19** `feat(inference): add tile DataLoader`
- [x] **20** `feat(inference): add throughput metrics`
- [x] **21** `feat(scripts): add tiling benchmark`
- [x] **22** `test(inference): add batching tests`

## C. Tiling correctness

- [x] **23** `test(inference): compare tiled vs full inference on small scene`
- [x] **24** `test(inference): add seam artifact test`
- [x] **25** `test(inference): add border handling test`
- [x] **26** `test(inference): add non-square scene test`
- [x] **27** `test(inference): add single-tile scene test`
- [x] **28** `test(inference): add 2048x2048 synthetic scene test`
- [x] **29** `test(inference): add hypothesis property tests for coverage`
- [x] **30** `docs: document tiling algorithm and guarantees`

## D. API tiling endpoints

- [x] **31** `feat(api): add POST /v1/predict/tile`
- [x] **32** `feat(api): add tile processing status`
- [x] **33** `feat(api): add progress counters`
- [x] **34** `feat(api): add cancellation hook`
- [x] **35** `test(api): add tiling endpoint tests`
- [x] **36** `docs: update API spec for tiling`

## E. Frontend timeline scaffold

- [x] **37** `feat(web): add Timeline types`
- [x] **38** `feat(web): use scene timeline endpoint`
- [x] **39** `feat(web): add TimelineSlider component`
- [x] **40** `feat(web): add date ticks`
- [x] **41** `feat(web): add play and pause button`
- [x] **42** `feat(web): add speed control`
- [x] **43** `feat(web): add selected date state`
- [x] **44** `feat(web): make layers follow selected date`
- [x] **45** `feat(web): prefetch adjacent dates`
- [x] **46** `feat(web): add timeline skeleton`
- [x] **47** `feat(web): add keyboard control for slider`
- [x] **48** `test(web): add timeline tests`
- [x] **49** `docs(web): document timeline`
- [x] **50** `chore(web): add timeline mock data`
- [x] **51** `style(web): add timeline accessibility roles`
- [x] **52** `test(web): add timeline integration test`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/17-work` into `main` with `--no-ff`.
