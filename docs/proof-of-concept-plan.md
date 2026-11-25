# Proof-of-concept plan: Apple Watch tremor-like motion monitor

Team 19 · IBEHS 5P06 · Presentation Thursday 3 December 2026, 3:50–4:10, UH B116 (Dr. Leung, Dr. Smith)
Working revision for team review. Values marked *provisional* are engineering targets set by the team, not clinical limits.

---

## 1. What the proof of concept must prove

**Design question.** Can a consumer smartwatch, worn as-is, capture wrist motion continuously and tell sustained tremor-like oscillation apart from rest *and from ordinary voluntary movement*, with accurate frequency estimates and honest handling of bad or missing data?

**The risky part.** Streaming samples to a laptop is routine engineering. The real risk, raised by Dr. Leung on 30 October and in the PR2 feedback ("test noisy signals and ordinary movement"), is **false detections during everyday movement**. Our 11 November reproduction check confirms the gap: mixed-motion inputs were detected in only 24 of 30 cases, and only 4 movement-only cases have been tested. The PoC is built around closing this gap with measured evidence.

**What we will show.**

1. Continuous wrist-down capture from an Apple Watch, streamed live to a dashboard.
2. Live classification that responds to tremor-like motion and **stays negative** during typing, reaching, waving, walking and other ordinary tasks.
3. Frequency accuracy against an **independent ground truth** (a mechanical rig at known frequencies).
4. Data-quality handling: gaps, delays and interruptions are flagged, never hidden.
5. Session summaries using the **tremor fraction** and **coverage** definitions from PR2, so the PoC is direct evidence for our design inputs.
6. An exploratory run on **PADS**, a public dataset recorded with Apple Watches from people with Parkinson's, to show the pipeline on real patient recordings.

**What we will not claim.** The PoC detects *tremor-like periodic motion* imitated by team members or produced by a rig. It does not diagnose Parkinson's, measure clinical severity or show any benefit to patients. The video and slides will say this explicitly (risk R-01).

---

## 2. Design decisions and their reasons

Each decision below is recorded in the Decision record (§12) so the reasoning appears in the DHF.

| # | Decision | Reason | Alternatives considered |
|---|---|---|---|
| D1 | **Apple Watch as the sensing platform** for the PoC | Supported motion APIs that give gyro and accelerometer data, nothing to build or wear-test, and the same device family as PADS, so our live data and the public dataset are comparable. Completes the platform comparison PR2 left open. | Samsung Watch (less accessible raw-sensor API for our team), WHOOP (no raw IMU access), custom IMU board (best control, but adds hardware and wear risk before the algorithm is proven) |
| D2 | **Wrist placement**, which supersedes the forearm working placement of 11 November for this PoC | Watch form factor; PADS is also wrist-worn. Forearm placement stays open for the custom-hardware route in Winter. | Forearm strap mount for the Watch (non-standard fit, worse comparability with PADS) |
| D3 | **Gyroscope (rotation rate) as the primary analysis channel**, with user acceleration as a secondary channel | Rest tremor at the wrist is largely rotational (pronation/supination, flexion/extension). Rotation rate is gravity-free, which matches our stakeholder brief and the units of the existing `features.c` thresholds (deg/s). Acceleration helps detect voluntary movement and serves as a cross-check. | Acceleration only (gravity leaks in when the wrist tilts) |
| D4 | **100 Hz sampling** | The highest rate `CMMotionManager` reliably supports on Apple Watch. Nyquist is 50 Hz, far above the 3.5–7.5 Hz band and its second harmonic. Matches PADS. | 50 Hz (works, but less margin), `CMBatchedSensorManager` at 200 Hz (evaluate in Winter; see §3.1) |
| D5 | **No vector-magnitude preprocessing** | Taking the magnitude of an oscillation centred on zero rectifies it and **doubles the apparent frequency**. The header of `features.c` already notes magnitude preprocessing was never validated. Both detectors use per-axis or principal-axis signals instead. | Gyro magnitude, as originally written in `features.c` |
| D6 | **Tremor band 3.5–7.5 Hz**, with 7.5–12 Hz power reported separately and never flagged | Parkinsonian rest tremor typically lies at 4–6 Hz; the margin covers individual variation. Flagging up to 12 Hz would report physiological tremor (8–12 Hz) as tremor-like (R-01). | 3–12 Hz (earlier draft and `features.c`), 3–8 Hz (PR2) |
| D7 | **4 s analysis window.** Live display updates every 0.5 s on sliding windows; summaries use non-overlapping 4 s windows | 0.25 Hz native resolution; each 2 s half-window still resolves 0.5 Hz for the stability check. Non-overlapping summary windows keep tremor fraction consistent with PR2's definitions. This changes PR2's 3 s window, and the change is recorded. | 3 s (PR2: 0.33 Hz resolution, and 1.5 s halves are too coarse for the stability check) |
| D8 | **Two candidate detectors compared on the same labelled data**, then one selected | PR2 feedback asked us to "use the findings to compare alternatives and justify the selection". Comparing against our existing code also keeps continuity with the verified evidence. | Silently replacing `features.c` |
| D9 | **Rest-tremor scope: windows dominated by voluntary movement are labelled "Movement, not assessed"** rather than negative | Rest tremor is defined at rest. Counting active movement as "no tremor" would inflate specificity and distort tremor fraction. Movement windows are counted and reported separately. | Treating movement windows as negative |
| D10 | **Thresholds are calibrated on one data set, frozen, then evaluated on a separate one** | Prevents tuning to the test data, so the reported numbers are honest. | Tuning on all data |
| D11 | **Presentation video recorded from the live system**; a live run is offered only in Q&A | The brief grades a video of at most 3 minutes. Recording removes the risk of the network or watchOS failing on the day. | Live-only demo |

---

## 3. System architecture

`Apple Watch (capture) → iPhone (relay) → laptop (FastAPI server + analysis + SQLite) → browser dashboard`

### 3.1 Watch capture app (SwiftUI, watchOS 10 or later)

- **Keeping capture alive.** Start an `HKWorkoutSession` (activity type *other*) on Start. A running workout session keeps the app running and the sensors live when the wrist is lowered or the screen turns off. Do not save the workout to Health (privacy, N8). If HealthKit is unavailable on our provisioning team, use a `WKExtendedRuntimeSession` (physical-therapy type) as a fallback. The "Return to Clock" setting is not relied on.
- **Sensors.** `CMMotionManager` device motion at a 0.01 s interval, recording `rotationRate` (converted to deg/s), `userAcceleration` (g), `gravity` (g, used to report wrist orientation) and the sensor `timestamp`. Each session records a wall-clock anchor at Start so sensor time can be mapped to real time. Also record the delivered sample rate.
- **Batching and transport.** Send batches about every 250 ms (about 25 samples) with `WCSession.sendMessageData` while the phone is reachable. Each batch carries the session UUID, a sequence number, the first and last sample timestamps and the sample count.
- **Local record.** The Watch writes every sample to a local session file. On Stop it sends an `end` event with the total sample count and a checksum, then queues the complete file with `transferFile`. The server uses that file to fill any gaps the live stream missed (§3.3).
- **Controls.** Start, Stop, and a task-label picker (Rest, Posture, Activity, Rig), echoed from the dashboard. Stop ends sensor capture and the workout session immediately, flushes the last batch and closes the session.
- **Later option.** `CMBatchedSensorManager` (watchOS 10+, requires a workout session) offers 200 Hz device motion delivered in roughly 1 s batches. Evaluate it in Winter for closer parity with the 208 Hz `features.c` configuration.

### 3.2 iPhone relay app (SwiftUI)

- Receives batches from the Watch and forwards each one to `POST /api/sessions/{id}/events` on the laptop, retrying with backoff. Retries are safe because the server deduplicates (§3.3).
- Shows Watch reachability, laptop reachability, batches sent, retry queue length and last round-trip time.
- The laptop address is entered once and saved, with a **Test connection** button that calls `GET /api/health`.

### 3.3 Laptop server (Python 3.12, FastAPI, NumPy, SciPy)

- **Events.** `start`, `samples`, `label`, `end` and `reconcile`. Each is keyed by session UUID and sequence number.
- **Storage.** SQLite tables for sessions, events and samples, with a unique constraint on (session, sequence), so duplicate or retried batches never duplicate samples. Any session can be exported to JSON Lines.
- **Reconciliation.** When the Watch's full session file arrives, the server compares it with the live record, backfills missing samples and marks the session **Complete** (counts and checksum match) or **Partial**, giving the number of missing samples.
- **Two clocks.** Analysis uses **sensor timestamps**. Liveness ("Signal delayed") uses **server receive time**. The two are never mixed.
- **Endpoints.**
  - `GET /api/health`: server, database and analysis version, used for preflight
  - `GET /api/sessions/latest`: current status
  - `WS /api/live`: pushes the trace, spectrum and status every 250 ms
  - `GET /api/sessions/{id}.jsonl`: export
  - `POST /api/replay/{id}`: replay a saved session
- **One analysis module, `motion_poc.analysis`, runs live, in replay and from the CLI (`python -m motion_poc.analyze recording.jsonl`).** Results are deterministic (float64, fixed configuration), and every window result is written with the configuration hash.
- **Configuration.** All thresholds live in `config/detector.toml`. Its hash is recorded when the values are frozen (D10) and shown on the dashboard.

### 3.4 Dashboard (browser)

- **Live trace:** gyroscope X, Y and Z (deg/s) for the last 15 s, with the current 4 s analysis window shaded.
- **Spectrum panel:** summed gyroscope power from 0 to 15 Hz, with the 3.5–7.5 Hz band shaded, the peak marked and the concentration band drawn. This shows *why* a window was or wasn't detected, which is the most persuasive part of the video.
- **Status card:** state, estimated frequency, in-band amplitude (deg/s), and quality indicators (delivered rate, largest gap, transport delay).
- **Window timeline:** one coloured cell per non-overlapping window (detected, not detected, movement, invalid). This previews the daily timeline planned for Winter.
- **Task label control:** the current label (Rest, Posture, Activity, Rig) is stored with every window (DI-04).
- **Session summary** after Stop (§4.4).
- A **Replay** badge is shown during replay, along with the configuration hash and analysis version.

### 3.5 Network

- The laptop runs **Windows Mobile Hotspot** (fixed address 192.168.137.1), and the iPhone joins it. Allow the server port through the Windows firewall on the private profile only, and bind the server to the hotspot interface. Campus Wi-Fi (eduroam) is not used because it usually blocks device-to-device traffic.
- Fallback: a travel router that we bring, with a fixed IP reservation for the laptop.
- No data leaves the local network (N8).

---

## 4. Analysis pipeline

### 4.1 Window validity (data quality)

A window is **Invalid (signal inconclusive)** if any of the following fails:

- all values are finite
- timestamps strictly increase
- the delivered rate is at least 90 Hz
- no gap between samples exceeds 50 ms
- no channel sits at the sensor's saturation value for more than 1% of samples

Invalid windows never display a frequency (DI-01) and are excluded from the tremor-fraction and coverage denominators (DI-03).

### 4.2 Two candidate detectors (D8)

**Common preprocessing.** Detrend each gyroscope axis linearly, then resample onto a uniform 100 Hz grid using sensor timestamps.

**Candidate A: existing `features.c` gate (baseline).**

- Project the three gyro axes onto the window's first principal component. This gives a signed 1-D signal, avoiding the magnitude problem (D5).
- Resample to 208 Hz and use 3 s windows of 624 samples, exactly the configuration used in the October and November checks.
- Call `features.c` unchanged through `ctypes`, as `replay_checks.py` already does.
- Apply the existing gate: peak between 3 and 12 Hz, tremor-to-low-band ratio above 0.30, tremor amplitude above 5 deg/s, prominence above 3.
- Report the result as-is. Because this gate accepts peaks up to 12 Hz, the comparison will show the effect of D6.

**Candidate B: spectral-concentration gate (new).**

1. Apply a Hann window to each axis. Compute periodograms zero-padded to a 0.05 Hz grid and sum the three axes. Summing makes the result largely independent of watch orientation.
2. Find the peak in 3.5–7.5 Hz and refine it with parabolic interpolation.
3. **Movement check (D9):** if gyro power in 0.3–3 Hz is at least *M* times the in-band power, or if low-band user acceleration RMS is at least *A_mov*, label the window **Movement, not assessed**.
4. Otherwise, label **Tremor-like motion detected** only if all of these hold:
   - in-band gyro RMS ≥ *T_amp* (starting value 5 deg/s, from `features.c`)
   - at least *C* of in-band power lies within ±0.5 Hz of the peak (starting value 0.5)
   - peak power ≥ *P* × the median spectral level from 1 to 15 Hz (starting value 3, from `features.c`)
   - the peaks of the two 2 s half-windows each lie within 0.5 Hz of the full-window peak
5. Otherwise, label **No tremor-like motion detected**.

Starting values are only starting points. Final values come from calibration (§5.4).

**Selection rule.** On the frozen evaluation set, pick the candidate with the higher specificity on ordinary movement (protects against R-01), provided its sensitivity meets PoC-R4 and its frequency error meets PoC-R3. If both meet every target, choose the one with lower frequency error. Record the comparison table and the choice in the Decision record. The dashboard and video use the selected detector; the other keeps running in the background and is logged, so the comparison can be repeated.

### 4.3 Live display behaviour

- **Collecting motion** until the first full window of valid data (about 4 s after Start).
- A new analysis runs every 0.5 s of sensor time.
- **Display hysteresis:** the shown label changes only after two consecutive windows agree, so it doesn't flicker. The raw decision for every window is logged unaltered and used for all metrics.
- **Signal delayed:** no samples received for 1 s of server time. Hide the estimate.
- **Interrupted:** no samples for 5 s, or the Watch reports the workout session ended. Start opens a fresh session with a new warm-up.

### 4.4 Session summary (after Stop)

Computed on non-overlapping 4 s windows, separately for each task label (no pooling across labels, DI-04):

- **Duration:** recorded time and assessable time.
- **Window counts** for each state: detected, not detected, movement, invalid.
- **Tremor fraction** = detected time ÷ (detected + not-detected time), as defined in PR2.
- **Coverage** = valid time ÷ recorded time, as defined in PR2. Movement time is shown separately.
- **Median frequency and amplitude** of detected windows only.
- **Integrity:** Complete or Partial, live and reconciled sample counts.
- A session stopped before any valid window shows **Insufficient data**.

---

## 5. Verification and validation

### 5.1 PoC requirements, traced to design inputs

| ID | Requirement (*provisional* targets) | Traces to | Method |
|---|---|---|---|
| PoC-R1 | **Continuity:** a 60-minute wrist-down session keeps streaming until Stop. At least 99.5% of expected samples arrive live and 100% after reconciliation. No suspension across 5 Start/Stop cycles. | DI-03, R-01 | §5.3 T1 |
| PoC-R2 | **Latency:** wrist motion appears on the chart within 1.0 s (95th percentile). The first classification appears within 5 s of the first sample. | DI-01 | §5.3 T2 |
| PoC-R3 | **Frequency accuracy:** absolute error ≤ 0.25 Hz for every rig frequency from 3.5 to 7.5 Hz, including between-bin frequencies. | DI-02 | §5.3 T3 |
| PoC-R4 | **Sensitivity:** at least 90% of valid windows detected during rig oscillation at or above the amplitude threshold, and during imitated tremor. | DI-02 | §5.3 T3, T4 |
| PoC-R5 | **Specificity:** at most 5% of valid windows detected during each ordinary-movement task and at rest. Every out-of-band rig frequency (2, 9 and 10 Hz) is rejected. | DI-02, R-01 | §5.3 T3, T5 |
| PoC-R6 | **Data quality:** 100% of windows containing an injected gap over 50 ms are flagged invalid. No invalid window displays a frequency. The coverage denominator excludes every gap. | DI-01, DI-03 | §5.3 T6 |
| PoC-R7 | **Integrity:** duplicated, reordered and retried batches leave sample counts unchanged. Live and reconciled counts agree after Stop. Replay and CLI reproduce every live window decision exactly. | DI-01 | §5.3 T7 |
| PoC-R8 | **Labels:** every window carries its task label, and summaries never pool across labels. | DI-04 | §5.3 T7 |
| PoC-R9 | **Privacy:** no traffic leaves the local network, no workout is saved to Health, and export requires an explicit action. | N8 | §5.3 T8 |
| PoC-R10 | **Usability (exploratory):** time from putting on the Watch to the first classification, and the number of steps a presenter needs. Recorded, with no acceptance limit yet. | DI-05 | During T4 and T5 |

**Why these targets.** Specificity is prioritized because false detections are our top hazard (R-01: a misleading timeline). The 0.25 Hz target is kept from DI-02 for consistency. Sensitivity and latency targets are team engineering targets for a usable live display. None of these targets is a clinical acceptance limit.

### 5.2 Ground truth

- **Mechanical rig (primary ground truth).** A digital servo, driven by an Arduino, rocks a forearm mock (3D-printed or PVC with a foam wrist) with the Watch strapped on, rotating about the forearm axis.
  - Settings: 2, 3.5, 4.0, 4.3, 5.0, 5.7, 6.0, 7.0, 7.5, 9 and 10 Hz, each at two amplitudes, one near *T_amp* and one at about 3 × *T_amp*.
  - The frequency is verified independently by counting frames in 240 fps phone video, plus a reference IMU (for example an MPU-6050 at 1 kHz) if one is available.
  - Ask the 4F lab coordinator about a vibration shaker as an alternative. This follows Dr. Smith's rig suggestion.
- **Imitated tremor (realism check).** Team members produce a pronation/supination oscillation with the hand resting on the thigh, paced by a metronome at 4, 5 and 6 Hz. Labels come from protocol segments marked on the dashboard. Imitation is not true tremor, and we say so.
- **PADS (exploratory, real patients).** See §5.3 T9. PADS has no per-window tremor labels, so it supports comparisons between groups, not sensitivity claims.

### 5.3 Test protocol

Participants are the four team members only (self-testing, §8). Each task is repeated 3 times for 60 s per person. The 2 s around each label change are excluded.

| Test | Content |
|---|---|
| **T1 Continuity** | Watch worn wrist-down, screen off, iPhone relay in the background, 60 minutes of mixed rest and activity, then 5 Start/Stop cycles. Record sample completeness, delivered rate, the largest gap and any suspensions. |
| **T2 Latency** | Tap the Watch firmly while the screen and wrist are both visible in one 240 fps video; count frames from tap to spike on the chart. 20 repetitions. Separately, time from Start to first classification. |
| **T3 Rig** | Every rig setting in §5.2, 3 runs of 60 s each. Frequency error, detection rate, out-of-band rejection. |
| **T4 Imitated tremor** | Metronome-paced 4, 5 and 6 Hz at rest. Detection rate and frequency agreement with the metronome. |
| **T5 Ordinary movement (negatives)** | Still on a table · resting on the lap · typing · handwriting · reaching and drinking from a cup · waving · walking with arm swing · stirring · **brushing teeth** · slow wrist rotations. Brushing teeth is a deliberately hard case: it is rhythmic at about 4–5 Hz and expected to fool any frequency-only detector. Report it honestly as a known limitation, and show how guided rest measurements and task labels address it. |
| **T6 Data quality** | Live: walk the iPhone out of range for 5–20 s and back. Replay: inject gaps of 30, 60, 100 and 500 ms and timestamp jitter of ±2 and ±5 ms into saved sessions. Check flagging, the coverage denominator, and that no frequency appears on invalid windows. Also run synthetic sines (3.5–7.5 Hz, between-bin frequencies, noise, mixed motion) through both detectors, reusing the 9 November synthetic inputs. |
| **T7 Integrity and parity** | Fault-injection relay: duplicate 20% of batches, reorder 10% and drop 5%. Confirm exact counts and that reconciliation succeeds. Re-run every recorded session through replay and the CLI, and diff the window decisions; zero differences are allowed. Audit task labels in summaries. |
| **T8 Privacy** | Capture laptop traffic during a session and confirm only hotspot-local addresses. Confirm no workout appears in Health. Confirm export works only when explicitly triggered. |
| **T9 PADS (exploratory)** | Confirm access terms, then run the rest and holding-task recordings through the selected detector. Report detected-window fraction per participant by group (Parkinson's, other diagnoses, healthy controls), with the distribution. Interpret as "the pipeline runs on real Apple Watch patient data and the groups differ or do not", not as accuracy. Confirm the device and sampling details against the dataset documentation. |

### 5.4 Calibration and evaluation split (D10)

- **Calibration set:** rig run 1, plus T4 and T5 sessions from two team members. Choose the Candidate B thresholds (*T_amp*, *C*, *P*, *M*, *A_mov*) from the trade-off curves to meet PoC-R5 first, then maximize sensitivity.
- **Freeze:** commit `detector.toml` and record its hash in the Decision record *before* the evaluation set is analysed.
- **Evaluation set:** rig runs 2 and 3, plus T4 and T5 sessions from the other two members. Report results from this set only.

### 5.5 Reporting

- A table for each condition: valid windows, detection rate with 95% Wilson interval, and frequency error (mean and maximum), for both candidates.
- Session-level results alongside window-level results, because windows within a session are correlated and the intervals are only approximate.
- Latency 50th and 95th percentiles, completeness figures, the T6 and T7 pass/fail lists, and the T9 distributions.
- Store raw sessions, configuration hashes and result tables under `Monitoring/Results/` with dates, following the existing convention of never overwriting historical evidence.

---

## 6. Presentation video (at most 3:00)

**Production.** Screen capture with OBS, plus a phone camera on the wrist and rig at 60 fps (240 fps for the latency shot). Sync them with a visible tap. Edit as a split screen: wrist on the left, dashboard on the right. Record narration separately, add captions, and show units on every number. Keep a fallback cut made entirely from replayed sessions, labelled **Replay**.

| Time | Scene | Shows |
|---|---|---|
| 0:00–0:15 | Problem and the risk we are testing | "Can a watch tell tremor-like motion from everyday movement?" |
| 0:15–0:30 | Setup | Watch, iPhone relay, laptop dashboard; one-line architecture graphic |
| 0:30–1:05 | Live: rest → imitated 5 Hz tremor → rest | Trace, spectrum peak entering the band, label and frequency updating, timeline cells |
| 1:05–1:45 | **Negatives**: typing, reaching for a cup, waving, walking | Label stays negative or shows Movement; spectrum shows why |
| 1:45–2:10 | Rig ground truth | Rig at 4.0 and 6.0 Hz; estimate matches; 9 Hz rejected |
| 2:10–2:25 | Robustness | Phone walked out of range → Signal delayed → recovery; summary marks the gap |
| 2:25–2:50 | Results | One table: sensitivity, specificity per task, frequency error, latency, completeness; one PADS chart |
| 2:50–3:00 | Limits and next step | Imitated motion, not patients; brushing teeth is a known limitation; Winter plan |

---

## 7. Presentation (10 minutes including video) and Q&A (7 minutes)

| Segment | Time | Owner | Content |
|---|---|---|---|
| Problem definition | 1:30 | Imran | Who is affected and why it matters; rest tremor vs other tremors; need statement; key parameters (4–6 Hz, amplitude range), constraints and assumptions |
| Proposed solution and design decisions | 2:00 | Mazen | Architecture; D1–D11 with reasons; tools used and why (§9) |
| Video demonstration | 3:00 | Michael (introduces) | §6 |
| Feasibility and risk | 2:00 | Michael and Imran | Results against PoC-R1–R10; detector comparison and selection; risk table (§10) with likelihood × severity |
| Next steps (Winter) | 1:30 | Fouzan | §11, with the challenges expected at each step |

**Q&A preparation.** Every member rehearses answers to all of these, not only their own section (Nov 6 feedback):

- Why an Apple Watch rather than custom hardware? What do we lose?
- How do you know imitated tremor is representative? (It isn't fully; the rig gives the frequency ground truth, and PADS gives real patient recordings.)
- How do you tell tremor from rhythmic voluntary motion such as brushing teeth? (Frequency alone can't; guided rest measurements and task labels address it; show the T5 result.)
- Why did you change the band, window length and channel from PR2 and `features.c`? (D3, D5, D6, D7; show the comparison table.)
- Weren't the thresholds just tuned to the test data? (D10: calibrate, freeze, evaluate on separate data.)
- What happens if data drops out? (Invalid windows, coverage, reconciliation.)
- What is the regulatory and ethics position? (Self-testing only; no clinical claims; TCPS 2 and the Medical Devices Regulations apply before any participant testing.)
- Where did electrical stimulation and damping go? (Damping was dropped; stimulation remains exploratory; see the Decision record.)
- What does a clinician get in the end? (The tremor-fraction and coverage timeline with context; previewed by the session summary.)

---

## 8. Safety, ethics and privacy

- **Participants.** The four team members only, imitating motion, with written agreement recorded as an addendum to the team charter. No patients and no recruitment. Confirm with Dr. Leung that self-testing needs no research ethics board review, and record the answer. TCPS 2 review is required before any outside participant.
- **Rig.** Pinch-point guard over the servo linkage, emergency power cut-off, no body part on the rig while it runs, and current-limited supply. Follow the iBioMed Health & Safety Manual; review in the 4F lab if we use lab space.
- **Data.** Local storage only on the team laptop; session files contain no names (member codes only); deleted on request. PADS used under its access terms, with no attempt to re-identify anyone. No workout saved to Health.
- **Claims.** "Tremor-like motion" on every screen and slide; no diagnosis, severity, medication or progression claims (R-01).

---

## 9. Tools and resources (identified and justified)

| Tool | Purpose | Justification | Owner | Cost |
|---|---|---|---|---|
| Apple Watch (watchOS 10+) and paired iPhone | Sensing and relay | Accessible gyro and accelerometer data; PADS comparability | Mazen | Team-owned |
| Mac with Xcode, and an Apple Developer account | Build and install the Watch and iPhone apps | Required to put apps on our own devices. A free account's builds expire after 7 days, so a paid account avoids reinstalls; confirm HealthKit capability (§3.1) | Mazen | US$99/yr if paid |
| Python 3.12, FastAPI, NumPy, SciPy, SQLite | Server, analysis, storage | Matches our existing replay tooling; one analysis path for live, replay and CLI | Fouzan, Mazen | Free |
| C compiler and `features.c` through `ctypes` | Candidate A baseline | Keeps continuity with the verified October and November evidence | Fouzan | Free |
| Servo, Arduino, 3D-printed or PVC forearm mock, guard | Ground-truth rig | Exact, repeatable frequencies; no human participants | Michael | About CA$40–80, claimed through IBEHS reimbursement |
| Phone slow-motion camera (240 fps) and optional reference IMU | Independent frequency and latency reference | Verifies the rig and measures end-to-end latency | Michael | Team-owned / ~CA$10 |
| Metronome app | Pacing imitated tremor | Known target frequency for human trials | Michael | Free |
| OBS and a video editor | Video production | Synchronized split-screen capture | Michael | Free |
| PADS dataset (PhysioNet) | Exploratory real-patient run | Apple Watch recordings from people with Parkinson's and controls | Imran | Free; access terms to confirm |

Costs are tracked in the Gantt plan, as Dr. Smith asked.

---

## 10. Risk analysis

Likelihood (L) and severity (S) are each scored from 1 to 5. Priority = L × S.

| ID | Risk | L | S | Priority | Mitigation | Verified by |
|---|---|---|---|---|---|---|
| R-01 | False detections during ordinary movement produce a misleading record | 4 | 5 | **20** | Narrow band (D6), movement state (D9), concentration and stability checks, specificity-first selection, frozen thresholds, explicit wording | T3, T5, PoC-R5 |
| R-06 | Campus network blocks devices from reaching each other | 4 | 4 | **16** | Laptop hotspot with a fixed address; travel router as fallback; video recorded in advance | Preflight `GET /api/health` |
| R-03 | Rhythmic voluntary tasks (brushing teeth) are indistinguishable by frequency | 5 | 3 | **15** | Guided rest measurements and task labels; reported as a known limitation; Winter: context tags and accelerometer posture features | T5 |
| R-04 | watchOS suspends capture when the wrist is lowered | 3 | 4 | 12 | Workout session (or extended runtime fallback); local Watch record and reconciliation | T1 |
| R-05 | WatchConnectivity stalls or drops batches | 3 | 3 | 9 | Liveness on server time, retries, deduplication, reconciliation via `transferFile` | T6, T7 |
| R-07 | Thresholds overfit to our own data | 3 | 4 | 12 | Calibration/evaluation split (D10); report both candidates | §5.4 |
| R-08 | Frequency doubling from magnitude preprocessing | 2 | 4 | 8 | No magnitude (D5); synthetic and rig checks | T3, T6 |
| R-09 | The rig doesn't resemble a human wrist (stiffness, damping) | 3 | 2 | 6 | Rig used for frequency truth only; imitated-tremor and PADS runs for realism | T4, T9 |
| R-10 | App provisioning expires or install fails before recording | 3 | 3 | 9 | Paid developer account or a reinstall checklist; record the video early | — |
| R-11 | Personal data mishandled (team recordings, PADS) | 2 | 4 | 8 | Local only, member codes, data-use terms, no Health saving | T8 |
| R-12 | Rig injures the operator (pinch, electrical) | 2 | 3 | 6 | Guard, cut-off, current limit, safety manual | Pre-use checklist |
| R-02 | Wear and power hazards (strap, heat), carried over from PR2 | 1 | 2 | 2 | Commercial watch used as intended | — |

---

## 11. Next steps for Winter

1. **Daily monitoring timeline.** Turn the session summary into the PR2 daily view (tremor fraction, frequency, coverage) with user-entered context (medication, meals, sleep, activity). *Challenge:* low coverage during unscheduled wear; compare guided and passive recording effort.
2. **Guided measurement protocol.** Standard rest and posture tasks with prompts, for comparable measurements (DI-04). *Challenge:* the effort a person with Parkinson's can sustain for repeated recordings.
3. **Detector improvement.** Posture features from gravity, accelerometer and gyroscope fusion, and `CMBatchedSensorManager` at 200 Hz. *Challenge:* rhythmic voluntary motion (R-03).
4. **Real-patient validation.** A full PADS analysis with predefined outcomes. Then, with TCPS 2 approval and Parkinson Canada or the HHS Movement Disorders Clinic, a small labelled study. *Challenge:* timelines for ethics review and recruitment.
5. **Clinician-facing report.** Content and format validated with a movement-disorder clinician. *Challenge:* avoiding diagnostic interpretation.
6. **Platform decision.** Apple Watch vs custom forearm sensing, using the evidence from this PoC.
7. **Electrical stimulation (exploratory).** A literature-based feasibility review only; no hardware until a safety case and supervisor approval exist.
8. **Quantified usability.** Acceptance limits for setup time, prompts and wear burden (DI-05), set with users.

---

## 12. DHF updates this plan requires

- **Decision record:** add D1–D11, the detector comparison table, the frozen configuration hash and the selection. Note that wrist placement supersedes the 11 November forearm working placement for the PoC.
- **Design inputs:** add PoC-R1–R10 with their traces; revise DI-02's band and window wording (D6, D7); note the "Movement, not assessed" state in the tremor-fraction and coverage definitions.
- **Risk table:** replace with §10, including likelihood and severity (a required PR2 change).
- **Monitoring results:** new dated folders for T1–T9; historical files left unchanged.
- **Meeting records:** the answer on whether self-testing needs ethics review, and the 4F lab equipment response.

---

## 13. Ownership

| Area | Lead | Reviewer |
|---|---|---|
| Watch and iPhone apps, server, dashboard, network | Mazen | Fouzan |
| Analysis module, both detectors, calibration, comparison, CLI and replay parity | Fouzan | Mazen |
| Rig, test protocol, data collection, video production | Michael | Imran |
| Physiological justification (band, amplitude, tasks), PADS analysis, risk table, ethics and safety, claim wording | Imran | Michael |
| Slides, rehearsal, Q&A preparation | Everyone | — |

Each lead gives a 15-minute walkthrough of their area to the rest of the team before rehearsal, so every member can explain the whole pipeline.

---

## 14. Build and verification order

1. **Capture first.** Watch app with a workout session and a local file; run T1 offline, analysed from files. Confirm the delivered rate and wrist-down continuity before building anything downstream.
2. **Analysis module and CLI** on the saved files and the 9 November synthetic inputs. Candidate A wrapper; Candidate B. Gap-injection tooling (T6 replay part).
3. **Rig build and T3**; imitated-tremor and negative sessions (T4, T5) for the calibration set. Calibrate, then freeze.
4. **Streaming path:** iPhone relay, server, SQLite deduplication, reconciliation, dashboard. Run T2, T6 (live part), T7 and T8.
5. **Evaluation set**, then the final comparison and selection. Run T9 on PADS.
6. **Record the video** (and the fallback replay cut); build slides from the results tables; update the DHF (§12).
7. **Full rehearsals** with timing, plus a Q&A drill in which each member answers questions outside their own section.

### Day-of checklist

- [ ] Laptop hotspot on; iPhone joined; `GET /api/health` passes on the iPhone's Test connection
- [ ] Watch charged above 80%; apps installed; provisioning valid
- [ ] Video file on the laptop and on a USB drive; replay session ready as a backup
- [ ] Dashboard shows the frozen configuration hash
