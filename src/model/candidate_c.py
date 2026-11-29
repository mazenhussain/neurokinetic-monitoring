"""Candidate C: logistic regression on window features.

A window is called tremor when the classifier score passes a threshold chosen so that
95% of the training windows without tremor stay below it, and the strongest peak
between 1 and 15 Hz lies in the 3.5-7.5 Hz tremor band (D6).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BAND = ["band_log", "concentration", "prominence", "move_log"]
CEPSTRAL = [f"cep_{i}" for i in range(12)]


@dataclass
class Detector:
    model: object
    threshold: float
    columns: list[str]

    @classmethod
    def train(cls, windows: pd.DataFrame, columns: list[str], specificity: float = 0.95) -> Detector:
        """windows: valid windows with a tremor label of 0 or 1."""
        model = make_pipeline(StandardScaler(), LogisticRegression(penalty=None, max_iter=1000))
        model.fit(windows[columns], windows["tremor"])
        scores = model.predict_proba(windows[columns])[:, 1]
        return cls(model, float(np.quantile(scores[windows["tremor"] == 0], specificity)), columns)

    def predict(self, windows: pd.DataFrame) -> np.ndarray:
        scores = self.model.predict_proba(windows[self.columns])[:, 1]
        in_band = windows["peak_hz"].between(3.5, 7.5)
        return ((scores > self.threshold) & in_band & windows["valid"]).to_numpy()
