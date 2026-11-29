# Design record: real-time tremor detector (Candidate C)

Team 19 · IBEHS 5P06 · For the Design History File · Last updated 29 November 2026

This record lists every design decision made while building our learned tremor detector, with the reason, the alternatives we rejected, and the evidence. It complements the PoC plan decisions D1–D11 (`proof-of-concept-plan.md` §2) and ADR 0002 (`decisions/0002-candidate-c.md`), which hold the full result tables. Decisions are numbered TD-01 onwards so they do not clash with D1–D11. Superseded decisions are kept, because the DHF must show how the design changed.

Work is tracked in issue #12 (PADS fix, PR #14) and issue #13 (Candidate C, PR #15, branch `agent/13-candidate-c`).

---

## 1. Goal and ground rules

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-01 | **Detect tremor in real time from causal sliding windows.** A decision uses only data already recorded. | The PoC and the final device monitor tremor as it happens (PoC §1). | Offline whole-recording analysis |
| TD-02 | **All detector code is our own.** The published ParaDigMa detector (Timmermans et al. 2025) is used only as a benchmark: LOSO sensitivity 0.61 (SD 0.20), specificity 0.97 (SD 0.05). Only general libraries (NumPy, SciPy, pandas, scikit-learn, h5py) are used. | The design must be the team's work and fully explainable in the DHF. | Using or adapting the ParaDigMa package or its pretrained model |
| TD-03 | **Every line of code is intentional and minimal.** No speculative options, unused parameters or extra layers; complexity is added only when a measured result justifies it. | Easier to review, explain and verify; fewer places for errors. | General-purpose framework code |
| TD-04 | **Specificity is protected first.** Any change must not raise false alarms. | False detections are our top hazard (R-01, score 20). | Maximising sensitivity alone |

## 2. Data sources

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-05 | **Parkinson@Home is the development and labelled test dataset.** (Supersedes the first proposal to develop on PADS.) | It is the only available dataset with **tremor labelled over time** from video, recorded in unscripted daily life, with a 200 Hz wrist gyroscope matching our primary channel (D3). It is open access, CC0, 4.4 GiB, downloaded and checksum-verified. | PADS (diagnosis labels only: tuning on it learns "is this a patient", not "is tremor happening now"); Monipar (see TD-07) |
| TD-06 | **PADS is an external Apple Watch check, not a development set.** It can measure (1) false alarms in healthy controls and (2) whether Parkinson's patients score higher than controls, but not sensitivity. | It is the same device as our PoC (Apple Watch Series 4, 100 Hz), but it has no tremor-time labels. | Treating diagnosis as a tremor label |
| TD-07 | **Monipar is an optional extra check only.** | Accelerometer only at 50 Hz (our detector is gyroscope-based), about 6 patients with video-checked labels, one rating per 30 s trial, and draft labels partly generated from 3.5–7.5 Hz band power (circular with our method). | Monipar as the main labelled dataset |
| TD-08 | **Raw and converted data live in the repo folder but are gitignored** (`data/raw/`, `data/converted/`, `data/models/`, `data/private/`). | Keeps paths simple for the team while keeping participant data and large files out of git (CONTRIBUTING rules). | Data outside the repo; committing data |
| TD-09 | **Cite the dataset with Radboud's required acknowledgement** ("Data were provided (in part) by the Radboud University, Nijmegen, The Netherlands"), recorded in `data-sources.md`. | Licence condition and academic honesty. | — |

## 3. Data conversion

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-10 | **Fix the PADS `--rest-only` filter** to the real task names `Relaxed` and `RelaxedTask` (PR #14). | The filter matched `Relaxed1/2` and `RelaxedTask1/2`, so it kept no real files; the test fixture used the same wrong names, so tests passed. | — |
| TD-11 | **Export Parkinson@Home label tables with a MATLAB script** (`export_pdathome_labels.m`) to CSV, then read them in Python. | The labels are MATLAB `table` and `categorical` objects that Python cannot read. | Reverse-engineering MATLAB's opaque object format |
| TD-12 | **Resample 200 → 100 Hz with `resample_poly` and linear edge padding.** | 100 Hz is the PoC rate (D4). The default IIR `decimate` lost about 1.1% of amplitude, and a plain FIR filter rang at the recording edges; a test checks a constant signal is preserved. | `scipy.signal.decimate` (IIR or FIR) |
| TD-13 | **Crop each recording to its video-labelled block** (pre/post medication for patients, pre/post for controls) and **skip blocks a participant does not have**. | Only labelled time can be scored; four controls (hc19, hc20, hc21, hc23) have no "post" block. | Keeping unlabelled sensor time |
| TD-14 | **Tremor patients keep only the wrist their tremor was labelled on; everyone else keeps both wrists.** (Supersedes "use the side with the higher OFF rest-tremor score" and "use the dominant hand".) | The video labels describe one side, and the dataset does not record hand dominance. Both wrists of people without tremor give more non-tremor data. The exported tremor sides match the paper's list for all 8 patients. | Most-affected side by UPDRS; dominant hand |
| TD-15 | **Labels are stored per recording as intervals** (`kind, start_s, end_s, code`) in `labels/<recording_id>.csv`, aligned to the recording start. | Keeps the existing signal CSV format unchanged and lets any windowing scheme be applied later. | Per-sample label columns |
| TD-16 | **Python 3.12 virtual environment with pinned minimum versions** (`requirements.txt`). | No Python on the machine had SciPy; a single environment keeps results reproducible across the team. | System Python 3.8 |

## 4. Windows and labels

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-17 | **4 s windows every 2 s for training and evaluation; live inference uses the same windows every 0.5 s.** | Matches D7 (0.25 Hz native resolution). A test shows one-at-a-time live results equal the batch results. | 3 s windows (PR2) |
| TD-18 | **Window tremor label by majority of its samples:** tremor (codes 1, 2, 3, 97), no tremor (0, 96, 98) or not assessable (99 or unlabelled, excluded from scoring); ties go to tremor. Recordings of people without tremor are all "no tremor". (Supersedes the "≥ 50% tremor coverage" rule.) | Codes come from the dataset's video annotation protocol. Excluding not-assessable time avoids scoring what the video could not see. | Coverage threshold with not-assessable time counted as negative |
| TD-19 | **Activity label by majority, with sub-codes merged** (e.g. stairs 5.1 → 5). | Enough detail to report results per activity (sitting, walking, car, cycling…). | Full sub-codes (too few windows each) |
| TD-20 | **A window with any sample gap over 50 ms is invalid and never called tremor.** | PoC validity rule (PoC-R6). A test checks a gap invalidates only the affected window. | Interpolating over gaps |

## 5. Features

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-21 | **One shared feature module** (`src/pipeline/features.py`) for training and live inference. | No train/serve drift (ADR 0001). | Separate copies |
| TD-22 | **Spectrum: detrend, Hann window, FFT zero-padded to a 0.05 Hz grid, power summed over the three axes.** | Summing power over axes makes features independent of watch orientation (tested by rotating the axes). The fine grid meets the 0.25 Hz frequency target (PoC-R3); tested at 3.5, 4.3, 5.7 and 7.5 Hz. No vector magnitude (D5). | Vector magnitude (doubles frequency); per-axis features (orientation dependent) |
| TD-23 | **Four band features:** tremor-band (3.5–7.5 Hz) log power, concentration of band power within ±0.5 Hz of its peak, peak prominence over the 1–15 Hz median, and voluntary-movement (0.3–3 Hz) to tremor-band power ratio. | Each has a physical meaning: how much tremor-band motion, how narrow, how distinct, and how much slow voluntary movement. | Raw spectra |
| TD-24 | **12 cepstral coefficients were built, tested and dropped.** | They added only 0.006 sensitivity, inside the confidence intervals (0.795 vs 0.789). Fewer features are easier to explain and less tied to one sensor's spectral shape. | Keeping them |

## 6. Detector

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-25 | **Standardised, unpenalised logistic regression on the four band features.** | Few parameters suit only 8 tremor patients; weights are interpretable; cheap enough for real time. | CNN on raw signals (needs hundreds of labelled subjects; about 2 hours of tremor in total); gradient boosting (overfitting risk; kept as a later comparison); hand-set spectral rules (Candidate B, kept as the explainable alternative) |
| TD-26 | **Threshold at 95% specificity on the training windows without tremor.** | Fixes the operating point from training data only, near the benchmark's operating point. | Tuning the threshold on test data |
| TD-27 | **Peak rule: a window is tremor only if its strongest 1–15 Hz peak lies in 3.5–7.5 Hz** (D6). | Costs 0.015 sensitivity but cuts false alarms by a third (5.1% → 3.3% of non-tremor windows). | No peak rule |
| TD-28 | **No separate movement-ratio gate.** | The classifier already uses the movement ratio as a feature, so a second hard threshold would duplicate it. | The plan's extra movement threshold |
| TD-29 | **Run confirmation (Revision 1): tremor is reported only for runs of at least 3 consecutive windows, and a confirmed run counts whole.** | 40% of false alarms were single windows against 4% of true detections. Raised specificity from 0.967 to 0.985 and made tremor time accurate (132 min detected vs 131 on video, previously 164). Cost: pooled sensitivity 0.789 → 0.729, and confirmation about 4 s later. | No rule; 2 in a row; score averaging over 3–5 windows (about 0.80 / 0.97, more false alarms) |

## 7. Evaluation method

| # | Decision | Reason | Alternatives rejected |
|---|---|---|---|
| TD-30 | **Split by person, never by window.** | Windows from the same person are highly similar; mixing them inflates results. | Random window split |
| TD-31 | **Lock one tremor patient away before any training: the lower median of tremor patients ranked by tremor-window count (pd21).** The other 48 people are the development set. (Supersedes "lock away one-third".) | A deterministic rule chosen before seeing results; a typical rather than an extreme patient. With only 8 tremor patients, locking a third would leave too few to develop on. | Locking a third of subjects; choosing by hand |
| TD-32 | **Leave-one-subject-out (LOSO) on the development set** for every comparison. | Each person is scored by a model that never saw them, which estimates performance on a new patient. Same method as the benchmark. | A single train/test split |
| TD-33 | **Freeze, then test the locked patient once.** `freeze` refuses to overwrite a model and prints its sha256; `test` refuses a second run (a `.tested` marker). | Prevents tuning to the test patient (D10, R-07). | Repeated testing |
| TD-34 | **Report pooled values with Wilson 95% CIs, per-person mean (SD), results by activity and by medication state, tremor minutes detected vs on video, and false tremor minutes per hour for people without tremor.** | Window accuracy alone hides how trustworthy tremor time is: the first locked test reported 18.2 min against 11.3 on video despite 0.95 specificity. | Pooled sensitivity and specificity only |
| TD-35 | **Compare variants at matched specificity (98.5%).** | Sensitivity values at different specificities are not comparable; run confirmation beat a simply raised threshold by about 2 points (0.727 vs 0.710). | Comparing raw sensitivity |
| TD-36 | **Adoption rule fixed before each experiment:** adopt a change only if sensitivity at 98.5% specificity rises by more than 0.02, both when scoring everyone and when scoring without pd08 and pd17. | Avoids adopting changes that are noise or that only work by ignoring probable label errors. | Deciding after seeing results |

## 8. Experiments tried and not adopted

| # | Experiment | Result | Decision |
|---|---|---|---|
| TD-37 | Tremor band from 3.0 Hz (pd02's tremor peaks near 3.3 Hz) | 0.718 vs 0.732 at 98.5% specificity | Not adopted: the wider band admits slow voluntary movement |
| TD-38 | Clean training labels: leave out "no tremor" people whose off-medication arm rest tremor (UPDRS 3.17a/b) is ≥ 2 (pd08, pd17) | 0.726 vs 0.732 | Not adopted |
| TD-39 | Scoring without pd08 and pd17 | Specificity 0.989 | Reported as a sensitivity analysis for probable unlabelled tremor, not as a better model |
| TD-40 | Frequency steadiness: range of the tremor-band peak over the current and two previous windows (8 s, past only) | 0.731 vs 0.732 (everyone); 0.748 vs 0.747 (without pd08, pd17) | Not adopted: it separates the classes (median 0.40 vs 1.15 Hz) but adds nothing beyond band concentration and the run rule; code removed |

Error analysis behind these: of 1,071 missed tremor windows, 72% had too low a classifier score, 23% were removed by the run rule and 5% had their peak outside the band. pd08 and pd17 caused 30% of remaining false alarms; 79% of false alarms happened while sitting.

## 9. Current results (frozen model `candidate_c_band_run3.joblib`, sha256 `14f60fe0e468`)

| Set | Sensitivity | Specificity | Tremor time |
|---|---|---|---|
| Development, LOSO pooled (48 people) | 0.729 (95% CI 0.715–0.743) | 0.985 (0.985–0.986) | 132 min detected vs 131 on video; 0.71 false min/h in people without tremor |
| Development, LOSO per person | 0.61 (SD 0.25) | 0.98 (SD 0.03) | |
| Locked patient pd21 (second look) | 0.676 (0.625–0.724) | 0.975 (0.971–0.979) | 12 min detected vs 11 on video |
| Benchmark (Timmermans et al. 2025) | 0.61 (SD 0.20) | 0.97 (SD 0.05) | |

pd21 has now been tested twice (once per frozen model), so it is less independent than a first look.

## 10. Known limitations and open items

- **Device transfer is unverified.** The model was trained on a Physilog 4 sensor; it must be checked on Apple Watch data (PADS and our own recordings) before its numbers are claimed for the Watch.
- **Small labelled set:** 8 tremor patients, so per-person results vary widely (SD 0.25).
- **Some "false alarms" are probably real tremor** labelled "no tremor" (pd08, pd17).
- **Rhythmic voluntary activity** (brushing teeth, stirring) remains a risk (R-03).
- **Next candidates**, each judged by TD-36: cross-axis consistency, accelerometer translation and posture, then a nonlinear model.

## 11. Verification evidence

- 23 automated tests (`tests/pipeline/test_features.py`, `tests/pipeline/test_pdathome.py`, `tests/model/test_candidate_c.py`): frequency accuracy, out-of-band rejection, orientation invariance, label rules, gap handling, live/batch equality, conversion, threshold specificity, peak and validity rules, run rule.
- Results logs in `data/private/` (not in git); frozen-model hashes in ADR 0002.
