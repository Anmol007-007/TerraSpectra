# Day 11 — Vision Transformer components; analytics panel scaffold (Week 3 start)

Goal: Spectral tokenisation, attention, encoder, SpectralViT; analytics sidebar scaffold with acreage utilities.

**Branch:** `day/11-work` · **Target:** exactly 52 commits (one per step) · Read `AGENTS.md` first.

Rule: Complete all steps for the day, run `make lint` + related tests, delete unnecessary files, then commit everything at the end of the day all at once and push to main.


## A. Tokenisation

- [x] **01** `feat(models): add spectral group tokenizer`
- [x] **02** `feat(models): add band grouping config`
- [x] **03** `feat(models): add spatial-spectral patch embedding`
- [x] **04** `feat(models): add linear projection to d_model`
- [x] **05** `feat(models): add learnable CLS token`
- [x] **06** `feat(models): add learned positional embedding`
- [x] **07** `feat(models): add sinusoidal positional option`
- [x] **08** `feat(models): add wavelength-aware positional encoding`
- [x] **09** `feat(models): add token dropout`
- [x] **10** `test(models): add tokenizer shape tests`

## B. Attention and encoder

- [x] **11** `feat(models): add multi-head self-attention`
- [x] **12** `feat(models): use scaled_dot_product_attention`
- [x] **13** `feat(models): add attention dropout`
- [x] **14** `feat(models): add MLP block`
- [x] **15** `feat(models): add GELU and LayerNorm pre-norm`
- [x] **16** `feat(models): add stochastic depth`
- [x] **17** `feat(models): add TransformerEncoderBlock`
- [x] **18** `feat(models): add encoder stack`
- [x] **19** `feat(models): add option to return attention weights`
- [x] **20** `test(models): add attention output shape tests`
- [x] **21** `test(models): add attention weights sum-to-one test`
- [x] **22** `test(models): add encoder gradient flow test`

## C. SpectralViT

- [x] **23** `feat(models): add ViTConfig dataclass`
- [x] **24** `feat(models): add SpectralViT class`
- [x] **25** `feat(models): implement forward with CLS pooling`
- [x] **26** `feat(models): add mean pooling option`
- [x] **27** `feat(models): add trunc-normal init`
- [x] **28** `feat(models): add parameter count helper`
- [x] **29** `feat(models): register SpectralViT`
- [x] **30** `test(models): add SpectralViT forward and backward test`

## D. Integration prep

- [x] **31** `feat(models): add CNN-to-token feature adapter`
- [x] **32** `feat(models): add reshape and group ops`
- [x] **33** `feat(models): add dimension validation errors`
- [x] **34** `test(models): add adapter tests`
- [x] **35** `feat(configs): merge hybrid settings into model.yaml`
- [x] **36** `docs: document token layout and shapes`

## E. Frontend analytics scaffold

- [x] **37** `feat(web): add AnalyticsPanel container`
- [x] **38** `feat(web): add collapsible right sidebar`
- [x] **39** `feat(web): add tabs component`
- [x] **40** `feat(web): add StatCard component`
- [x] **41** `feat(web): add stat skeleton state`
- [x] **42** `feat(web): add AnalyticsSummary types`
- [x] **43** `feat(web): add mock analytics JSON`
- [x] **44** `feat(web): add analytics selector hooks`
- [x] **45** `feat(web): add cells to acres computation`
- [x] **46** `test(web): add acreage computation tests`
- [x] **47** `feat(web): add recharts wrapper component`
- [x] **48** `feat(web): add chart theme tokens`
- [x] **49** `feat(web): make charts responsive`
- [x] **50** `feat(web): add empty state component`
- [x] **51** `test(web): add AnalyticsPanel tests`
- [x] **52** `docs(web): document analytics components`

---
End of day: run `scripts/check_commits.sh` (expects >= 52). Merge `day/11-work` into `main` with `--no-ff`.
