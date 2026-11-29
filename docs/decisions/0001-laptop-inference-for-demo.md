# 0001 - Run the model on a laptop for the demo

**Context:** The demo needs live tremor inference. The Watch/iPhone app (PR #6) only captures motion and delivers a CSV after recording stops.

**Decision:** Train, evaluate and run inference in Python (`src/model/`, `src/live/`). The phone app is capture and display only. Preprocessing lives once in `src/pipeline/features.py` and is imported by both training and live inference.

**Consequences:** No duplicated preprocessing, so no train/serve drift. The app needs a way to stream samples to the laptop while recording; this is not built yet. On-device Core ML inference is a possible later step and would need its own ADR.
