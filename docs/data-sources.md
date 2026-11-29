# Data sources

Public motion datasets used to develop and test the tremor detector: what they are, where the team copy lives, and how to convert them into the PoC format.

Owner: Fouzan Pasha · Last updated: 2026-11-28

## What this is and why

The PoC detector has to do two things: catch real Parkinson's tremor, and stay quiet during ordinary movement like typing, eating or brushing teeth (risk R-01, tests T5 and T9 in `docs/proof-of-concept-plan.md`). Our own Watch recordings come from team members only, so we also test on public recordings:

- **PADS** has real Parkinson's patients wearing Apple Watches. It is the only dataset here with Parkinson's patients, and the one the detector is built and tuned on.
- **The other datasets** are healthy people doing everyday activities. The detector should flag none of them.

Every dataset stores its data differently. `src/pipeline/convert_datasets.py` turns all of them into one format, the same as the Watch app export (PR #6), so the analysis code reads every source the same way.

## Where the data is

- **Download it yourself** from the links in the tables below. All datasets in "Datasets for the PoC" are public; no account is needed except where noted.
- **Not in git.** CONTRIBUTING.md bans patient and participant data in the repo, and large files stay out of plain git. Put downloads in `data/raw/` and converter output in `data/converted/`; both are git-ignored, so they stay out of commits.
- **Licences:** keep each dataset's licence file with its download, and cite the dataset in any report or slide that uses it (see Citations). PADS is for non-commercial use only.
- **Our own Watch recordings** are participant data: never in git. Where the team stores them is still to be decided.

## Status

| Dataset | Downloaded | Converted | Notes |
|---|---|---|---|
| PADS | Yes | In progress | 20-file check passed: 99.7 Hz, no gaps, groups read from patient files |
| PAMAP2 | Yes | Not yet | |
| WISDM | Yes | Not yet | 20 Hz; see sample-rate note |
| watchHAR | Yes | Not yet | Column names to confirm |
| CADDI | Yes | Not yet | Column names to confirm |
| Toothbrushing (brush + wrist) | Yes | Not yet | Column names to confirm |
| Parkinson@Home | Yes | Yes | 200 Hz resampled to 100 Hz; tremor and activity labels in `pdathome/labels/` |

## The converted format

Each recording becomes one CSV in `converted/<dataset>/`:

| Column | Unit | Notes |
|---|---|---|
| `time_s` | seconds | Starts at 0 |
| `gyro_x_deg_s`, `gyro_y_deg_s`, `gyro_z_deg_s` | deg/s | Rotation rate; the detector's main signal |
| `acc_x_g`, `acc_y_g`, `acc_z_g` | g | Only when the dataset has acceleration |

`converted/index.csv` has one row per recording:

| Column | Meaning |
|---|---|
| `recording_id` | File name without `.csv` |
| `dataset`, `subject`, `task`, `wrist` | Where the recording came from |
| `group` | `PD` Parkinson's · `HC` healthy · `DD` other diagnosis (e.g. essential tremor) |
| `condition` | Diagnosis text from the dataset (PADS only) |
| `fs_hz` | Measured sample rate |
| `max_gap_s` | Largest gap between samples; over 0.05 s fails the PoC validity check |
| `n_samples`, `duration_s`, `has_acc`, `source` | Size, length, and original file |

PADS acceleration has gravity already removed (Apple "user acceleration"), so its `acc_*_g` values sit near 0 g at rest rather than 1 g. Other datasets may include gravity.

## Using the data

1. Download the datasets you need into `data/raw/` (links below). For the PoC, start with PADS.
2. Convert them (see "Converting"). This takes a few minutes per dataset.
3. Read `data/converted/index.csv` to pick recordings, for example:

```python
import pandas as pd

index = pd.read_csv("data/converted/index.csv")
pd_rest = index[(index.dataset == "pads") & (index.group == "PD") & index.task.str.startswith("Relaxed")]
for rec in pd_rest.itertuples():
    signal = pd.read_csv(f"data/converted/{rec.dataset}/{rec.recording_id}.csv")
    # signal.time_s, signal.gyro_x_deg_s, ...
```

Everyone running the same converter on the same downloads gets identical files, so results are comparable across the team.

## Datasets for the PoC

| Dataset | Who | What it records | Use | Size | Licence | Download |
|---|---|---|---|---|---|---|
| **PADS** | **Parkinson's patients**, other movement disorders (incl. essential tremor), healthy controls; 469 people | Apple Watch on both wrists, accelerometer + gyroscope, 11 short clinic tasks | Develop, tune and test the detector on real tremor | 735 MB | Non-commercial (see PhysioNet page) | [PhysioNet](https://physionet.org/content/parkinsons-disease-smartwatch/1.0.0/) · [zip](https://physionet.org/content/parkinsons-disease-smartwatch/get-zip/1.0.0/) |
| **Monipar** | 21 Parkinson's patients, 7 healthy | Smartwatch accelerometer during set exercises; tremor labels for selected subjects | Check detections against labelled tremor | small | See Zenodo record | [Zenodo](https://zenodo.org/records/8104853) |
| **Parkinson@Home** | 24 Parkinson's (8 with tremor), 24 healthy; at least 1 h each at home, before and after medication | Gyroscope + accelerometer on both wrists, 200 Hz, unscripted daily life; tremor and activities labelled from video | Train and test the detector on real, labelled tremor | 4.4 GB | CC0 (open access) | [Radboud](https://data.ru.nl/collections/di/dcmn/DSC_pdtremor_t0000359a_966) |
| **PAMAP2** | 9 healthy | Dominant-wrist IMU at 100 Hz: walking, cycling, housework, computer work, sports | False-alarm testing | 656 MB | CC BY 4.0 | [UCI](https://archive.ics.uci.edu/dataset/231) |
| **watchHAR** | Healthy | Smartwatch on both hands: brushing teeth, typing, writing, washing, using a phone, walking | False-alarm testing | 503 MB | CC BY 4.0 | [Zenodo](https://zenodo.org/record/7092552) |
| **CADDI** | 12 healthy | Galaxy Watch 5 at 100 Hz: typing, writing, mouse, drinking, other classroom tasks | False-alarm testing | not stated | CC BY | Link in the [paper](https://arxiv.org/pdf/2503.02853) |
| **Toothbrushing (brush + wrist)** | 22 healthy, 120 sessions | Wrist IMU while brushing teeth | False-alarm testing: the hardest rhythmic case | not stated | CC BY 4.0 | [Mendeley](https://data.mendeley.com/datasets/hx5kkkbr3j/) |
| **WISDM** | 51 healthy | Smartwatch gyroscope at 20 Hz, 18 activities × 3 min | False-alarm testing (low rate, see note) | small | CC BY 4.0 | [UCI](https://archive.ics.uci.edu/dataset/507) |

**Sample-rate note:** the PoC marks windows below 90 Hz invalid. WISDM (20 Hz) can only be used if that check is relaxed for it, and the change must be reported with the results.

## Later (needs a request, or not needed for Dec 3)

| Dataset | Who | Why later | Access |
|---|---|---|---|
| [COPS](https://osf.io/5xvwn/) | 66 Parkinson's patients, about 6 days each | Home recordings with tremor diaries; accelerometer only | Open (OSF) |
| [SP22](https://ieee-dataport.org/node/9919) | 45 healthy adults imitating rest tremor | Checks that imitated tremor resembles real tremor | IEEE DataPort login, may need subscription |
| [Levodopa Response Study](https://www.synapse.org/#!Synapse:syn20681023/wiki/594678) | 31 Parkinson's, 4 days | Clinician scores across the medication cycle | Synapse account + request |
| PPMI Verily Study Watch | 800+ (Parkinson's, at-risk, controls) | Large home dataset, 100 Hz accelerometer + gyroscope | Qualified-researcher application |

The full list of 38+ datasets, with reasons for each, is in the team doc "Motion data sources: public recordings and devices".

## Converting

Commands below are for Windows PowerShell, run from the repo root. On Mac or Linux use `python3` instead of `py` and `/` instead of `\`.

**1. Set up and self-test** (should print `8 passed`):

```
py -m pip install numpy pandas pytest
py -m pytest -q tools\data
```

**2. Put downloads in `data\raw\`.** Some zips contain another zip or a doubled folder; unzip until you reach real folders. To find the PADS root (the folder that directly contains `movement` and `patients`):

```
Get-ChildItem data\raw -Recurse -Directory | Where-Object Name -in 'movement','patients' | ForEach-Object FullName
```

**3. PADS.** Try 20 files first, then everything. Add `--rest-only` to keep only the two resting tasks (Relaxed, RelaxedTask).

```
py tools\data\convert_datasets.py pads --root "<PADS root>" --out data\converted --limit 20
py tools\data\convert_datasets.py pads --root "<PADS root>" --out data\converted
```

**4. PAMAP2 and WISDM.** `--root` can be any folder above the data; the script searches inside it.

```
py tools\data\convert_datasets.py pamap2 --root data\raw\pamap2 --out data\converted
py tools\data\convert_datasets.py wisdm  --root data\raw\wisdm --out data\converted
```

**Parkinson@Home.** Download every file listed in its `MANIFEST.txt` from the WebDAV link on the dataset page and check them with `sha256sum -c MANIFEST.txt`. The label tables are MATLAB objects that Python cannot read, so first export them once in MATLAB (writes `labels_csv/` next to the data), then convert. Tremor patients keep only the wrist their tremor was labelled on; everyone else keeps both wrists.

```
matlab -batch "cd src/pipeline; export_pdathome_labels('<Parkinson@Home folder>')"
py src\pipeline\convert_datasets.py pdathome --root "<Parkinson@Home folder>" --out data\converted
```

**5. Other CSV datasets** (watchHAR, CADDI, toothbrushing). Look at one file to see its column names, then use `generic`:

```
py tools\data\convert_datasets.py inspect "<one .csv file>"
py tools\data\convert_datasets.py generic --dataset watchhar --out data\converted `
  --input "data\raw\watchhar\**\smartwatch_*.csv" `
  --gyro-cols <x>,<y>,<z> --gyro-unit rad_s --time-col <time> `
  --path-regex "(?P<subject>user_\d+)/(?P<task>[^/]+)/"
```

Confirmed `generic` commands:

| Dataset | Command |
|---|---|
| watchHAR | _TBD_ |
| CADDI | _TBD_ |
| Toothbrushing (brush + wrist) | _TBD_ |

**6. Summary of everything converted:**

```
py tools\data\convert_datasets.py check --out data\converted
```

It prints, per dataset: recordings, subjects, hours, median sample rate, how many recordings are below 90 Hz, how many have a gap over 50 ms, and the group counts.

**Re-running** a dataset replaces its rows in `index.csv`; other datasets are kept.

## Citations

- Varghese J, Brenner A, Plagwitz L, van Alen C, Fujarski M, Warnecke T. *PADS – Parkinsons Disease Smartwatch dataset* (v1.0.0). PhysioNet, 2024. https://doi.org/10.13026/m0w9-zx22. Also: Varghese J et al. *Machine Learning in the Parkinson's disease smartwatch (PADS) dataset*. npj Parkinson's Disease 10, 9 (2024).
- Timmermans NA et al. *Parkinson@Home - IMU sensor data and video annotations for real-life tremor detection* (v2). Radboud University, 2025. https://doi.org/10.34973/2xxa-g520. Required acknowledgement: "Data were provided (in part) by the Radboud University, Nijmegen, The Netherlands". Method and benchmark: Timmermans NA et al. *A generalizable and open-source algorithm for real-life monitoring of tremor in Parkinson's disease.* npj Parkinson's Disease (2025).
- Sigcha L et al. *Monipar: movement data collection tool to monitor motor symptoms in Parkinson's disease using smartwatches and smartphones.* Dataset: https://zenodo.org/records/8104853
- Reiss A, Stricker D. *PAMAP2 Physical Activity Monitoring.* UCI Machine Learning Repository, 2012.
- Weiss G. *WISDM Smartphone and Smartwatch Activity and Biometrics Dataset.* UCI Machine Learning Repository, 2019. https://doi.org/10.24432/C5HK59
- watchHAR: University of Oxford, Department of Computer Science. https://zenodo.org/record/7092552
- Marquez-Carpintero L et al. *CADDI: An in-Class Activity Detection Dataset using IMU data from low-cost sensors.* https://arxiv.org/abs/2503.02853
- Hussain Z et al. *Dataset for Toothbrushing Activity Using Brush-Attached and Wearable Sensors.* Mendeley Data, 2021. https://doi.org/10.17632/hx5kkkbr3j.1
- COPS: *Continuous observation of Parkinsonian symptoms using symptom diaries & wearable accelerometry.* Scientific Data, 2026. https://doi.org/10.17605/OSF.IO/5XVWN
