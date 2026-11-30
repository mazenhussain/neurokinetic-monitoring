# Development results: adopted tremor detector (run-3 model)

How well the adopted tremor detector, Candidate C with the 3-window run rule, does on the 48 people it was developed on. Each person is scored by a model that never saw their data.

- **Model:** `data/models/candidate_c_band_run3.joblib` (sha256 `14f60fe0e468`, not in git). It uses 4 band features plus the peak rule, and reports tremor only after 3 windows in a row (about 8 s).
- **Data:** Parkinson@Home, 48 development people (7 with labelled tremor). pd21 is kept aside for the locked test and is not included here.
- **Reproduce:** `python src/model/evaluate_c.py loso --converted <converted folder> --features band`. The result is the same on every run, because nothing in it is random.
- **Full decision and comparisons:** [ADR 0002](../decisions/0002-candidate-c.md) and the [design record](../tremor-detector-design-record.md).

## Terms

| Term | Meaning |
|---|---|
| Window | A 4-second slice of the wrist signal, one every 2 seconds. The detector decides "tremor" or "no tremor" for each one. |
| Sensitivity | Of the windows with tremor on video, the share the detector caught. |
| Specificity | Of the windows without tremor, the share the detector correctly left alone. 1 minus specificity is the false-alarm rate. |
| Leave-one-subject-out | Each person is tested on a model trained on the other 47, so no one is scored on data the model learned from. |
| Pooled | All windows from all people are counted together. People with more data weigh more. |
| Per person | The value is computed for each person and then averaged. The SD in brackets shows how much people differ. |
| 95% CI | The range the true value very likely falls in, given how much data there is. |

## Headline results

| Measure | Result | What it means |
|---|---|---|
| Pooled sensitivity | **0.729** (95% CI 0.715–0.743), 2,854 of 3,916 tremor windows | Catches about 3 in 4 tremor windows. |
| Pooled specificity | **0.985** (95% CI 0.985–0.986), 306,003 of 310,546 other windows | 1.5% of non-tremor windows are false alarms. |
| Per-person sensitivity | 0.61 (SD 0.25), 7 tremor patients | Detection varies a lot between patients. |
| Per-person specificity | 0.98 (SD 0.03), 48 people | False alarms are consistently low. |
| Tremor time, tremor patients | **132 min detected vs 131 min on video** | Total tremor time is almost exact. |
| False tremor, people without tremor | 0.71 min per hour | Under a minute of false tremor per hour. |

**Benchmark:** Timmermans et al. (2025), on the same dataset with the same leave-one-subject-out method, reported per-person sensitivity 0.61 (SD 0.20) and specificity 0.97 (SD 0.05). Our per-person sensitivity matches theirs and our specificity is higher. The comparison is close but not exact, because we label windows our own way and include both wrists for people without tremor.

## By activity

Activities come from the video labels. "–" means there was no tremor during that activity, so sensitivity cannot be measured.

| Activity | Tremor windows | Sensitivity | Other windows | Specificity |
|---|---:|---:|---:|---:|
| Sitting | 3,304 | 0.77 | 173,925 | 0.98 |
| Standing | 392 | 0.61 | 62,213 | 0.99 |
| Walking | 185 | 0.38 | 55,808 | 1.00 |
| Turning | 11 | 0.27 | 1,171 | 1.00 |
| Stairs | 10 | 0.40 | 1,599 | 1.00 |
| Laying | 4 | 1.00 | 6,512 | 1.00 |
| Transitions | 7 | 0.00 | 1,205 | 1.00 |
| Cross-trainer | 3 | 0.33 | 140 | 1.00 |
| Cycling | 0 | – | 1,356 | 0.97 |
| Running | 0 | – | 38 | 1.00 |
| Scooter | 0 | – | 162 | 0.92 |
| Car | 0 | – | 1,166 | 0.95 |
| Push-ups | 0 | – | 42 | 1.00 |
| Unknown | 0 | – | 5,037 | 1.00 |
| Unlabelled | 0 | – | 172 | 1.00 |

- **Works best at rest:** sitting accounts for 84% of all tremor windows and has the best sensitivity (0.77).
- **Misses tremor during walking (0.38):** arm swing covers the tremor signal.
- **Most false alarms come from vehicles:** scooter (0.92), car (0.95) and cycling (0.97) have the lowest specificity, because vibration looks like tremor.
- **Ignore rows with very few tremor windows** (turning, stairs, laying, transitions, cross-trainer). With 3–11 windows, one window more or less changes the value a lot.

## Tremor patients, before and after medication

| Medication state | Tremor windows | Sensitivity | Other windows | Specificity |
|---|---:|---:|---:|---:|
| Before medication | 2,816 | 0.69 | 12,305 | 0.93 |
| After medication | 1,100 | 0.84 | 7,116 | 0.96 |

- Before medication there is far more tremor, but the detector catches less of it and raises more false alarms.
- So the detector is weakest when patients are unmedicated, which is when tremor matters most.
- Some of the "false alarms" here are probably real tremor that the video screening did not label (see pd08 and pd17 in ADR 0002).

## Caveats

- The 3-window run length was chosen on this same development data, so these numbers are slightly optimistic. The locked test on pd21 (sensitivity 0.676, specificity 0.975, 12 min detected vs 11 on video) is the check on unseen data.
- Only 7 development patients have tremor, so per-person results vary widely.
- The model was trained on a Physilog 4 wrist sensor. It must be checked on Apple Watch data before these numbers are claimed for the watch.
