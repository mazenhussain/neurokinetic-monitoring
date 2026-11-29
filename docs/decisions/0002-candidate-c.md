# 0002 - Candidate C: our own learned tremor detector, trained on Parkinson@Home

**Context:** The PoC needs a tremor detector with evidence from real, labelled tremor. Parkinson@Home (Radboud University, CC0) has 200 Hz wrist gyroscope data with video-annotated tremor and activities for 25 people with Parkinson's (8 with tremor) and 24 controls, recorded during unscripted daily life. Timmermans et al. (2025) published a detector on it: leave-one-subject-out sensitivity 0.61 (SD 0.20), specificity 0.97 (SD 0.05). All code here is ours; the published result is used only as a benchmark.

**Decision:**
- **Data:** `convert_datasets.py pdathome` resamples to 100 Hz (the PoC rate). Tremor patients keep only the wrist their tremor was labelled on; everyone else keeps both wrists, because the dataset does not record hand dominance. MATLAB exports the label tables first (`export_pdathome_labels.m`), because Python cannot read them.
- **Windows and labels:** 4 s windows every 2 s. A window's tremor label is the majority of its samples: tremor (codes 1, 2, 3, 97), no tremor (0, 96, 98), or not assessable (99 or unlabelled, excluded). Windows with a gap over 50 ms are invalid.
- **Features (`features.py`):** the spectrum summed over the three axes, so watch orientation does not matter. From it: tremor-band (3.5-7.5 Hz) power, how concentrated that power is around its peak, how much the peak stands out, and voluntary-movement (0.3-3 Hz) power relative to tremor-band power.
- **Detector (`candidate_c.py`):** standardised logistic regression. The threshold is set so 95% of training windows without tremor fall below it. A window is called tremor only if it also has its strongest 1-15 Hz peak inside 3.5-7.5 Hz (D6) and is valid.
- **New dependencies:** scikit-learn (logistic regression, scaling), joblib (saving the model), h5py (reading the dataset), scipy (resampling, spectra).
- **Evaluation split:** one tremor patient is locked away before any training: the lower median of the tremor patients ordered by number of tremor windows. That is **pd21**. The other 48 people are the development set.

**Development results (leave-one-subject-out, 48 people):**

| Variant | Sensitivity, per person | Specificity, per person | Pooled sensitivity | Pooled specificity |
|---|---|---|---|---|
| **Band features + peak rule (chosen)** | **0.71 (SD 0.18)** | **0.96 (SD 0.04)** | 0.789 (95% CI 0.776-0.802) | 0.967 |
| Band + 12 cepstral features + peak rule | 0.72 (SD 0.18) | 0.96 (SD 0.04) | 0.795 (0.782-0.807) | 0.968 |
| Band features, no peak rule | 0.73 (SD 0.18) | 0.94 (SD 0.04) | 0.804 (0.791-0.816) | 0.949 |
| Benchmark (Timmermans et al. 2025) | 0.61 (SD 0.20) | 0.97 (SD 0.05) | | |

- The cepstral features add 0.006 sensitivity, inside the confidence intervals, so the 4-feature model is kept: simpler to explain, and less tied to one sensor's spectral shape.
- The peak rule costs 0.015 sensitivity but cuts false alarms by a third (5.1% to 3.3% of non-tremor windows). It stays, because false detections are our top risk (R-01).
- Weakest settings: riding in a car or scooter (specificity 0.87-0.89), cycling (0.93), and tremor patients' non-tremor windows before medication (0.88). Tremor while walking is detected only half the time (0.49).
- The comparison with the benchmark is close but not exact: we include pd25, use both wrists for people without tremor, and label windows our own way.

**Frozen model:** `data/models/candidate_c_band.joblib` (not in git), sha256 `dcd87081ff34`. Trained on all 48 development people; threshold 0.0207. Standardised weights: band power +1.05, concentration +0.31, prominence -0.23, movement ratio -1.68.

**Locked-patient test (pd21, run once with the frozen model):**
- Sensitivity 0.794 (95% CI 0.748-0.834, 270 of 340 tremor windows); specificity 0.953 (95% CI 0.947-0.958, 5523 of 5798 windows). Both are in line with the development results.
- Before medication: sensitivity 0.81, specificity 0.94. After: 0.78 and 0.97.
- **Tremor time is overestimated:** 18.2 minutes detected against 11.3 on video. Tremor fills only 6% of this person's windows, so even 5% false alarms on the other 94% roughly equal the true detections. Window accuracy alone does not make tremor time trustworthy; the next step is fewer false alarms (posture gate, combining evidence over time) before tremor time is reported.

**Consequences:** The same `features.py` and frozen model run live on 4 s windows every 0.5 s. Batch and one-at-a-time results are identical (tested). The model was trained on a Physilog 4 sensor, so it must be checked on Apple Watch data (PADS, our own recordings) before its numbers are claimed for the Watch.
