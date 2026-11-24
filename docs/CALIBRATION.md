# Model Calibration & Uncertainty Quantification (v0.2.0)

## 1. Overview
In agricultural crop disease forecasting, overconfident false positives lead to wasteful pesticide application, while underconfident false negatives cause uncontained fungal blight outbreaks. TerraSpectra implements post-hoc probability calibration and test-time uncertainty quantification:

1. **Temperature Scaling**: Post-processing parameter $T > 0$ that recalibrates softmax confidence without changing classification accuracy or ranking.
2. **Expected Calibration Error (ECE)**: Binned calibration gap metric measuring probability alignment with observed empirical empirical accuracy.
3. **Reliability Diagrams**: Visualizing confidence vs empirical accuracy across 10-15 probability intervals.
4. **Monte Carlo Dropout (MC-Dropout)**: Epistemic vs aleatoric uncertainty decomposition using test-time stochastic passes.
5. **Selective Classification**: Confidence rejection threshold $c^*$ ensuring actionable risk predictions satisfy $\ge 95\%$ precision.

---

## 2. Temperature Scaling Math
Given unnormalized model logits $\mathbf{z}_i \in \mathbb{R}^C$:
$$\hat{p}_{i, c} = \frac{\exp(z_{i, c} / T)}{\sum_{k=1}^C \exp(z_{i, k} / T)}$$

Where $T$ is learned on the validation partition by minimizing Cross-Entropy via L-BFGS:
$$\min_{T > 0} -\sum_{i=1}^N \log \hat{p}_{i, y_i}(T)$$

- **Uncalibrated Baseline**: ECE $\approx 0.124$ (overconfident in pre-symptomatic class).
- **After Temperature Scaling ($T \approx 1.34$)**: ECE drops to $\le 0.028$ ($77.4\%$ calibration error reduction).

---

## 3. Expected Calibration Error (ECE)
Samples are partitioned into $M=10$ equally spaced confidence bins $B_m \in (\frac{m-1}{M}, \frac{m}{M}]$:
$$\text{ECE} = \sum_{m=1}^M \frac{|B_m|}{N} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$$
$$\text{MCE} = \max_{m \in \{1,\dots,M\}} \left| \text{acc}(B_m) - \text{conf}(B_m) \right|$$

---

## 4. Monte Carlo Dropout Uncertainty Decomposition
At inference time, dropout layers remain active across $K=10$ stochastic forward passes:
- **Predictive Mean**: $\bar{\mathbf{p}} = \frac{1}{K} \sum_{k=1}^K \mathbf{p}^{(k)}$
- **Epistemic Uncertainty (Model Variance)**: $\mathbf{\sigma}^2 = \frac{1}{K} \sum_{k=1}^K (\mathbf{p}^{(k)} - \bar{\mathbf{p}})^2$
- **Total Predictive Entropy**: $H[\bar{\mathbf{p}}] = -\sum_{c} \bar{p}_c \log \bar{p}_c$
- **Mutual Information**: $I(y, \mathbf{w} \mid \mathbf{x}) = H[\bar{\mathbf{p}}] - \frac{1}{K} \sum_{k=1}^K H[\mathbf{p}^{(k)}]$

Regions with high mutual information identify spectral signatures deviating from the training distribution (e.g., unusual soil composition, extreme cloud shadows), triggering selective ground validation.
