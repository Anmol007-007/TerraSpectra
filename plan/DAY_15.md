# Day 15 — Evaluation, calibration, robustness, export; analytics polish (End of Week 3, tag v0.2.0)

Goal: Quantified performance incl. lead time; calibrated uncertainty; polished analytics UX.

**Branch:** `day/15-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. Evaluation

- [x] **01** `feat(eval): add lead-time analysis`
- [x] **02** `feat(eval): add per-horizon metrics`
- [x] **03** `feat(eval): add ROC-AUC`
- [x] **04** `feat(eval): add PR-AUC`
- [x] **05** `feat(eval): add spatial block metrics`
- [x] **06** `feat(eval): add zone-level precision and recall`
- [x] **07** `feat(eval): add false alarm rate`
- [x] **08** `feat(eval): add cost-benefit pesticide simulation`
- [x] **09** `feat(eval): add report generator`
- [x] **10** `feat(eval): add evaluation plots`
- [x] **11** `feat(eval): save evaluation JSON`
- [x] **12** `test(eval): add evaluation tests`

## B. Calibration

- [x] **13** `feat(calibration): add temperature scaling`
- [x] **14** `feat(calibration): add reliability diagram`
- [x] **15** `feat(calibration): add ECE metric`
- [x] **16** `feat(calibration): add MC-dropout inference`
- [x] **17** `feat(calibration): add uncertainty map output`
- [x] **18** `feat(calibration): add confidence thresholds`
- [x] **19** `test(calibration): add calibration tests`
- [x] **20** `docs: document calibration`

## C. Robustness

- [x] **21** `feat(eval): add noise robustness test`
- [x] **22** `feat(eval): add band-drop robustness test`
- [x] **23** `feat(eval): add cloud robustness test`
- [x] **24** `feat(eval): add distribution shift test`
- [x] **25** `feat(eval): add seed variance study`
- [x] **26** `feat(eval): add robustness stats`
- [x] **27** `docs: add robustness report`
- [x] **28** `test(eval): add robustness test harness`

## D. Model export

- [x] **29** `feat(export): save state_dict with config`
- [x] **30** `feat(export): attempt TorchScript export`
- [x] **31** `feat(export): attempt ONNX export`
- [x] **32** `docs: finalise model card`
- [x] **33** `feat(export): add model version file`
- [x] **34** `test(export): add export load tests`

## E. Frontend polish

- [x] **35** `feat(web): add analytics summary header`
- [x] **36** `feat(web): add total acres KPI`
- [x] **37** `feat(web): add at-risk acres KPI`
- [x] **38** `feat(web): add trend delta indicator`
- [x] **39** `feat(web): add uncertainty overlay toggle`
- [x] **40** `feat(web): show confidence in details`
- [x] **41** `feat(web): add export map as PNG`
- [x] **42** `feat(web): add export analytics CSV`
- [x] **43** `style(web): add print stylesheet`
- [x] **44** `feat(web): add dark mode`
- [x] **45** `feat(web): add theme toggle`
- [x] **46** `feat(web): persist sidebar state`
- [x] **47** `feat(web): add keyboard navigation`
- [x] **48** `style(web): polish tooltips`
- [x] **49** `test(web): add KPI tests`
- [x] **50** `chore(web): run axe accessibility audit`
- [x] **51** `perf(web): reduce rerenders in analytics`
- [x] **52** `chore: tag v0.2.0, update changelog and week 3 weekly write-up (<100 words: built, fixes, challenges, learnings)`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/15-work` into `main` with `--no-ff`.
