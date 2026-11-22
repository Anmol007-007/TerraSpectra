# Day 13 — Ablations, attention analysis, explainability; chemical anomalies panel

Goal: Evidence that ViT improves accuracy via cross-spectrum correlations; anomalies visualised.

**Branch:** `day/13-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. Ablation study

- [x] **01** `feat(experiments): add ablation config schema`
- [x] **02** `feat(experiments): add cnn-only run config`
- [x] **03** `feat(experiments): add vit-only run config`
- [x] **04** `feat(experiments): add hybrid run config`
- [x] **05** `feat(experiments): add PCA components sweep 16 32 64`
- [x] **06** `feat(experiments): add patch size sweep 7 11 15`
- [x] **07** `feat(experiments): add band group size sweep`
- [x] **08** `feat(experiments): add ablation runner script`
- [x] **09** `feat(experiments): add results aggregation`
- [x] **10** `feat(experiments): add ablation plot`
- [x] **11** `docs: generate ablation table markdown`
- [x] **12** `docs: write ablation conclusions`

## B. Attention analysis

- [x] **13** `feat(explain): add attention extraction hooks`
- [x] **14** `feat(explain): add attention rollout`
- [x] **15** `feat(explain): add per-band importance`
- [x] **16** `feat(explain): add wavelength importance plot`
- [x] **17** `feat(explain): save importance to JSON`
- [x] **18** `feat(explain): add spectral attention heatmap`
- [x] **19** `feat(explain): add top-k important bands list`
- [x] **20** `test(explain): add attention rollout tests`
- [x] **21** `feat(scripts): add analyse_attention.py`
- [x] **22** `docs: document attention findings`

## C. Training improvements

- [x] **23** `feat(training): add cosine restarts scheduler`
- [x] **24** `feat(training): add stochastic weight averaging`
- [x] **25** `feat(training): add mixup in training loop`
- [x] **26** `feat(training): add label-noise robustness option`
- [x] **27** `feat(training): add hard negative mining`
- [x] **28** `feat(training): add multi-seed averaging script`
- [x] **29** `feat(training): add checkpoint averaging`
- [x] **30** `test(training): add SWA and averaging tests`

## D. Explainability

- [x] **31** `feat(explain): add 3D Grad-CAM`
- [x] **32** `feat(explain): add integrated gradients option`
- [x] **33** `feat(explain): save saliency maps`
- [x] **34** `test(explain): add Grad-CAM tests`

## E. Frontend anomalies

- [x] **35** `feat(web): add ChemicalAnomaly type`
- [x] **36** `feat(web): add anomalies mock data`
- [x] **37** `feat(web): add AnomalyList component`
- [x] **38** `feat(web): add AnomalyChart component`
- [x] **39** `feat(web): add wavelength bar chart`
- [x] **40** `feat(web): add severity badges`
- [x] **41** `feat(web): add sort and filter for anomalies`
- [x] **42** `feat(web): link anomaly click to map highlight`
- [x] **43** `feat(web): highlight affected band range`
- [x] **44** `feat(web): add band info tooltip`
- [x] **45** `feat(web): add chlorophyll indicator`
- [x] **46** `feat(web): add water stress indicator`
- [x] **47** `feat(web): add PRI indicator`
- [x] **48** `feat(web): add anomalies legend`
- [x] **49** `test(web): add anomaly component tests`
- [x] **50** `docs(web): document anomalies UI`
- [x] **51** `test(web): add anomalies integration test`
- [x] **52** `style(web): polish anomalies spacing`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/13-work` into `main` with `--no-ff`.
