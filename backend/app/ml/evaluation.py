from __future__ import annotations

from dataclasses import dataclass
from typing import List
import numpy as np
from sklearn.linear_model import Ridge

from app.ml.feature_engineering import build_time_series_features


@dataclass
class ChronologicalEvalResult:
    evaluated: bool
    baseline_mae: float | None
    ridge_mae: float | None
    selected_method: str
    note: str


def evaluate_models_chronologically(series: np.ndarray) -> ChronologicalEvalResult:
    """
    Compare a 7-day moving-average baseline against a Scikit-learn Ridge
    regressor using an explicit chronological holdout (first 80% train,
    final 20% test). Never uses random train/test splitting.
    """
    values = np.asarray(series, dtype=float)
    if len(values) < 28 or np.allclose(values, values[0]):
        return ChronologicalEvalResult(
            evaluated=False,
            baseline_mae=None,
            ridge_mae=None,
            selected_method="Moving Average Baseline",
            note="Insufficient variance or history length for chronological model comparison; using transparent moving average.",
        )

    df = build_time_series_features(values)
    if len(df) < 20:
        return ChronologicalEvalResult(
            evaluated=False,
            baseline_mae=None,
            ridge_mae=None,
            selected_method="Moving Average Baseline",
            note="Fewer than 20 feature rows available; defaulting to transparent moving average.",
        )

    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]
    feature_cols = ["day_index", "dow_sin", "dow_cos", "lag_1", "rolling_7", "rolling_14"]

    y_test = test_df["consumption"].to_numpy()
    baseline_preds = test_df["rolling_7"].to_numpy()
    baseline_mae = float(np.mean(np.abs(y_test - baseline_preds)))

    model = Ridge(alpha=1.0)
    model.fit(train_df[feature_cols].to_numpy(), train_df["consumption"].to_numpy())
    ridge_preds = np.clip(model.predict(test_df[feature_cols].to_numpy()), 0.0, None)
    ridge_mae = float(np.mean(np.abs(y_test - ridge_preds)))

    selected = (
        "Scikit-learn Ridge + Trend Baseline"
        if ridge_mae <= baseline_mae
        else "Trend-Adjusted Moving Average Baseline"
    )
    note = (
        f"Chronological 80/20 holdout on synthetic history: Baseline MAE={baseline_mae:.2f}, "
        f"Ridge MAE={ridge_mae:.2f}. Illustrative synthetic comparison only—not clinical validation."
    )
    return ChronologicalEvalResult(
        evaluated=True,
        baseline_mae=round(baseline_mae, 3),
        ridge_mae=round(ridge_mae, 3),
        selected_method=selected,
        note=note,
    )
