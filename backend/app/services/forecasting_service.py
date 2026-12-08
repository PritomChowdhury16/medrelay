from __future__ import annotations

from typing import List, Optional
import numpy as np

from app.ml.forecasting import DemandForecast, forecast_daily_demand
from app.repositories.base import MedRelayRepository


class ForecastingService:
    def __init__(self, repo: MedRelayRepository) -> None:
        self._repo = repo

    def get_batch_demand_forecast(
        self,
        batch_id: str,
        fallback_daily: float,
        horizon_days: int = 14,
        series: Optional[np.ndarray] = None,
    ) -> DemandForecast:
        arr: np.ndarray = series if series is not None else self._repo.get_consumption_series(batch_id)
        return forecast_daily_demand(arr, fallback_daily=fallback_daily, horizon_days=horizon_days)

    def build_stock_trajectory(
        self,
        *,
        batch_id: str,
        current_stock: int,
        safety_stock: int,
        fallback_daily: float,
        horizon_days: int,
        series: Optional[np.ndarray] = None,
    ) -> List[dict]:
        arr = series if series is not None else self._repo.get_consumption_series(batch_id)
        forecast = self.get_batch_demand_forecast(batch_id, fallback_daily, horizon_days, series=arr)

        hist_tail = arr[-7:] if len(arr) >= 7 else arr
        if len(hist_tail) == 0:
            hist_tail = np.full(7, fallback_daily, dtype=np.float32)

        running = float(current_stock)
        hist_stocks = [round(running, 1)]
        for usage in reversed(hist_tail):
            running += float(usage)
            hist_stocks.insert(0, round(running, 1))

        points: List[dict] = []
        hist_len = len(hist_tail)
        for i in range(hist_len + 1):
            offset = i - hist_len
            usage_val = float(hist_tail[i]) if i < hist_len else forecast.estimated_daily_consumption
            points.append(
                {
                    "day_label": "Today" if offset == 0 else f"Day {offset}",
                    "day_offset": offset,
                    "historical_stock": hist_stocks[i],
                    "forecasted_stock": float(current_stock) if offset == 0 else None,
                    "safety_stock": safety_stock,
                    "daily_demand": round(usage_val, 1),
                }
            )

        projected = float(current_stock)
        for d in range(1, horizon_days + 1):
            daily_burn = forecast.daily_projections[d - 1]
            projected = max(0.0, round(projected - daily_burn, 1))
            points.append(
                {
                    "day_label": f"Day +{d}",
                    "day_offset": d,
                    "historical_stock": None,
                    "forecasted_stock": projected,
                    "safety_stock": safety_stock,
                    "daily_demand": daily_burn,
                }
            )
        return points
