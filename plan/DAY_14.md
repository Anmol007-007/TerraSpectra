# Day 14 — 21-day forecast: temporal labels/model, risk-zone detection; zone UI

Goal: Predict blight three weeks ahead; extract the 5-acre red zone as GeoJSON; highlight on map.

**Branch:** `day/14-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. Temporal labels and data

- [x] **01** `feat(data): add multi-horizon label generator`
- [x] **02** `feat(data): add horizons 7 14 21 days`
- [x] **03** `feat(data): add temporal dataset returning K acquisitions`
- [x] **04** `feat(data): add sequence stacking of cubes`
- [x] **05** `feat(data): add temporal pooling option`
- [x] **06** `feat(data): add delta features between dates`
- [x] **07** `feat(data): add time encoding`
- [x] **08** `feat(data): add temporal split by dates`
- [x] **09** `test(data): add temporal dataset tests`
- [x] **10** `docs: document temporal labels`

## B. Temporal model

- [x] **11** `feat(models): add temporal encoder module`
- [x] **12** `feat(models): add GRU temporal option`
- [x] **13** `feat(models): add transformer temporal option`
- [x] **14** `feat(models): fuse spatial spectral and temporal features`
- [x] **15** `feat(models): add forecast days output`
- [x] **16** `feat(models): add per-horizon heads`
- [x] **17** `feat(training): add ordinal forecast loss`
- [x] **18** `feat(training): add survival-style loss option`
- [x] **19** `feat(training): add lead-time metric`
- [x] **20** `test(models): add temporal model tests`
- [x] **21** `feat(training): add train_temporal script`
- [x] **22** `test(training): add temporal smoke training test`

## C. Zone detection

- [x] **23** `feat(inference): add risk threshold map`
- [x] **24** `feat(inference): add connected components labelling`
- [x] **25** `feat(inference): add minimum area filter`
- [x] **26** `feat(inference): polygonize zones with rasterio.features`
- [x] **27** `feat(inference): add polygon simplification`
- [x] **28** `feat(inference): add zone statistics`
- [x] **29** `feat(inference): compute zone area in acres`
- [x] **30** `feat(inference): rank zones by risk`
- [x] **31** `test(inference): add 5-acre hotspot detection test`
- [x] **32** `feat(inference): add GeoJSON export of zones`
- [x] **33** `test(inference): add zone geometry tests`
- [x] **34** `feat(cli): add extract-zones command`

## D. Frontend zones

- [x] **35** `feat(web): add RiskZone types`
- [x] **36** `feat(web): add zones mock GeoJSON`
- [x] **37** `feat(web): add zones PolygonLayer`
- [x] **38** `feat(web): add red highlight styling`
- [x] **39** `feat(web): add pulsing outline animation`
- [x] **40** `feat(web): add zone labels`
- [x] **41** `feat(web): add ZoneList panel`
- [x] **42** `feat(web): add zone click selection`
- [x] **43** `feat(web): add fit-to-zone action`
- [x] **44** `feat(web): add ZoneDetails card`
- [x] **45** `feat(web): show area in acres`
- [x] **46** `feat(web): add lead time badge`
- [x] **47** `feat(web): add recommended action text`
- [x] **48** `feat(web): add min-risk filter for zones`
- [x] **49** `test(web): add zone layer tests`
- [x] **50** `docs(web): document zones UI`
- [x] **51** `test(web): add zone selection integration test`
- [x] **52** `style(web): polish zone visuals`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/14-work` into `main` with `--no-ff`.
