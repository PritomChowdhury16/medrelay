from __future__ import annotations

from dataclasses import dataclass
from typing import List
import numpy as np

from app.ml.evaluation import ChronologicalEvalResult, evaluate_models_chronologically


@dataclass
class DemandForecast:
    estimated_daily_consumption: float
    recent_trend_pct: float
    method_name: str
    eval_note: str
    daily_projections: List[float]


def forecast_daily_demand(
    series: np.ndarray,
    fallback_daily: float,
    horizon_days: int,
) -> DemandForecast:
    """
    Transparent baseline demand estimator with trend adjustment and optional
    chronological Scikit-learn comparison. Handles missing history and zero consumption.
    """
    values = np.asarray(series, dtype=float)
    if len(values) == 0:
        est = max(0.0, float(fallback_daily))
        return DemandForecast(
            estimated_daily_consumption=round(est, 2),
            recent_trend_pct=0.0,
            method_name="Fallback Static Baseline (Missing History)",
            eval_note="No historical consumption array available; using batch static consumption average.",
            daily_projections=[round(est, 2)] * horizon_days,
        )

    if float(np.sum(values)) == 0.0 and fallback_daily <= 0.0:
        return DemandForecast(
            estimated_daily_consumption=0.0,
            recent_trend_pct=0.0,
            method_name="Zero-Consumption Guard",
            eval_note="Historical consumption is zero; projected daily burn remains 0.0.",
            daily_projections=[0.0] * horizon_days,
        )

    recent_7 = float(np.mean(values[-7:])) if len(values) >= 7 else float(np.mean(values))
    prior_14 = (
        float(np.mean(values[-21:-7]))
        if len(values) >= 21
        else float(np.mean(values[: max(1, len(values) - 7)]))
    )

    if prior_14 > 0:
        trend_pct = ((recent_7 - prior_14) / prior_14) * 100.0
    else:
        trend_pct = 0.0

    # Mild dampened trend factor so short spikes inform demand without exploding forecasts
    trend_factor = 1.0 + max(-0.2, min(0.35, (trend_pct / 100.0) * 0.5))
    estimated_daily = max(0.0, recent_7 * trend_factor)
    if estimated_daily == 0.0 and fallback_daily > 0:
        estimated_daily = float(fallback_daily)

    eval_res: ChronologicalEvalResult = evaluate_models_chronologically(values)

    projections: List[float] = []
    for d in range(1, horizon_days + 1):
        # Smoothly dampened forward projection
        step_factor = 1.0 + (trend_factor - 1.0) * max(0.4, 1.0 - d / max(30, horizon_days * 2))
        projections.append(round(max(0.0, recent_7 * step_factor), 2))

    return DemandForecast(
        estimated_daily_consumption=round(estimated_daily, 2),
        recent_trend_pct=round(trend_pct, 1),
        method_name=eval_res.selected_method,
        eval_note=eval_res.note,
        daily_projections=projections,
    )
