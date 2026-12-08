from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

from app.core.exceptions import ResourceNotFoundError
from app.data.seed_data import DEMO_REFERENCE_DATE
from app.repositories.base import MedRelayRepository
from app.services.forecasting_service import ForecastingService
from app.services.inventory_service import compute_days_until_expiry


def classify_stockout_risk(days_remaining: float, lead_time_days: int) -> str:
    if days_remaining <= max(5.0, lead_time_days * 0.7):
        return "Critical"
    if days_remaining <= max(10.0, float(lead_time_days + 2)):
        return "High"
    if days_remaining <= 21.0:
        return "Medium"
    return "Low"


def horizon_risk(days_remaining: float, window_days: int) -> str:
    if days_remaining <= window_days * 0.5:
        return "Critical"
    if days_remaining <= window_days:
        return "High"
    if days_remaining <= window_days * 1.5:
        return "Medium"
    return "Low"


class StockoutService:
    def __init__(self, repo: MedRelayRepository, forecasting: ForecastingService) -> None:
        self._repo = repo
        self._forecasting = forecasting

    def predict_for_batch(
        self,
        batch: Dict[str, Any],
        horizon_days: int = 14,
        include_series: bool = True,
        med: Optional[Dict[str, Any]] = None,
        fac: Optional[Dict[str, Any]] = None,
        series: Optional[Any] = None,
    ) -> Dict[str, Any]:
        med = med if med is not None else self._repo.get_medicine(batch["medicine_id"])
        fac = fac if fac is not None else self._repo.get_facility(batch["facility_id"])
        days_until_expiry = compute_days_until_expiry(batch["expiry_date"])
        raw_qty = int(batch["available_quantity"])
        usable_stock = 0 if days_until_expiry < 0 else raw_qty

        arr = series if series is not None else self._repo.get_consumption_series(batch["id"])
        forecast = self._forecasting.get_batch_demand_forecast(
            batch["id"],
            fallback_daily=float(batch["average_daily_consumption"]),
            horizon_days=horizon_days,
            series=arr,
        )
        est_daily = forecast.estimated_daily_consumption
        edge_flags: List[str] = []

        if days_until_expiry < 0:
            edge_flags.append("EXPIRED_INVENTORY")
        if raw_qty == 0:
            edge_flags.append("ZERO_INVENTORY")
        if est_daily <= 0.0:
            edge_flags.append("ZERO_CONSUMPTION")
        if len(arr) == 0:
            edge_flags.append("MISSING_HISTORY")
        if forecast.recent_trend_pct >= 15.0:
            edge_flags.append("SUDDEN_DEMAND_INCREASE")

        if usable_stock <= 0:
            days_remaining = 0.0
        elif est_daily <= 0.0:
            days_remaining = 999.0
        else:
            days_remaining = round(usable_stock / est_daily, 1)

        if days_remaining >= 365.0:
            stockout_date = "No stockout in 12 mo"
        else:
            ref = date.fromisoformat(DEMO_REFERENCE_DATE)
            stockout_date = (ref + timedelta(days=int(days_remaining))).isoformat()

        lead = int(batch["lead_time_days"])
        safety = int(batch["minimum_safety_stock"])
        risk_category = (
            "Low"
            if est_daily <= 0.0 and usable_stock > 0
            else classify_stockout_risk(days_remaining, lead)
        )

        evidence: List[str] = []
        if days_until_expiry < 0:
            evidence.append(f"Batch {batch['batch_number']} is expired ({abs(days_until_expiry)}d past expiry); usable stock is 0.")
        if raw_qty == 0:
            evidence.append("Available stock is currently 0 units.")
        if est_daily <= 0.0:
            evidence.append("Historical daily consumption is 0.0; no depletion projected until usage resumes.")
        if forecast.recent_trend_pct >= 15.0:
            evidence.append(f"Recent consumption increased by +{forecast.recent_trend_pct}% compared to prior baseline.")
        if usable_stock <= safety and est_daily > 0:
            evidence.append(f"Usable stock ({usable_stock}) is at or below minimum safety stock ({safety}).")
        if days_remaining < lead and est_daily > 0:
            evidence.append(f"Days of stock remaining ({days_remaining}d) is shorter than replenishment lead time ({lead}d).")
        if not evidence:
            evidence.append("Stock coverage currently tracks within normal operating buffer parameters.")

        trajectory = (
            self._forecasting.build_stock_trajectory(
                batch_id=batch["id"],
                current_stock=usable_stock,
                safety_stock=safety,
                fallback_daily=float(batch["average_daily_consumption"]),
                horizon_days=horizon_days,
            )
            if include_series
            else []
        )

        return {
            "batch_id": batch["id"],
            "medicine_id": batch["medicine_id"],
            "medicine_name": med["name"] if med else batch["medicine_id"],
            "facility_id": batch["facility_id"],
            "facility_name": fac["short_name"] if fac else batch["facility_id"],
            "unit": batch["unit"],
            "usable_stock": usable_stock,
            "safety_stock": safety,
            "lead_time_days": lead,
            "average_daily_consumption": float(batch["average_daily_consumption"]),
            "estimated_daily_consumption": est_daily,
            "recent_trend_pct": forecast.recent_trend_pct,
            "days_of_stock_remaining": days_remaining,
            "estimated_stockout_date": stockout_date,
            "risk_7d": "Low" if est_daily <= 0 and usable_stock > 0 else horizon_risk(days_remaining, 7),
            "risk_14d": "Low" if est_daily <= 0 and usable_stock > 0 else horizon_risk(days_remaining, 14),
            "risk_30d": "Low" if est_daily <= 0 and usable_stock > 0 else horizon_risk(days_remaining, 30),
            "risk_category": risk_category,
            "prediction_method": forecast.method_name,
            "ml_comparison_note": forecast.eval_note,
            "supporting_evidence": evidence,
            "edge_case_flags": edge_flags,
            "forecast_series": trajectory,
            "is_demo_data": True,
        }

    def list_predictions(
        self,
        *,
        medicine_id: Optional[str] = None,
        facility_id: Optional[str] = None,
        risk_category: Optional[str] = None,
        horizon_days: int = 14,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        batches = self._repo.list_batches()
        med_map = {m["id"]: m for m in self._repo.list_medicines()}
        fac_map = {f["id"]: f for f in self._repo.list_facilities()}

        if medicine_id and medicine_id != "ALL":
            if medicine_id not in med_map:
                raise ResourceNotFoundError("Medicine", medicine_id)
            batches = [b for b in batches if b["medicine_id"] == medicine_id]
        if facility_id and facility_id != "ALL":
            if facility_id not in fac_map:
                raise ResourceNotFoundError("Facility", facility_id)
            batches = [b for b in batches if b["facility_id"] == facility_id]

        if hasattr(self._repo, "get_consumption_series_map"):
            series_map = self._repo.get_consumption_series_map(batches)  # type: ignore[attr-defined]
        else:
            series_map = {b["id"]: self._repo.get_consumption_series(b["id"]) for b in batches}

        results = [
            self.predict_for_batch(
                b,
                horizon_days=horizon_days,
                include_series=False,
                med=med_map.get(b["medicine_id"]),
                fac=fac_map.get(b["facility_id"]),
                series=series_map.get(b["id"]),
            )
            for b in batches
        ]
        if risk_category and risk_category != "ALL":
            results = [r for r in results if r["risk_category"].lower() == risk_category.lower()]

        results.sort(key=lambda r: r["days_of_stock_remaining"])
        top = results[:limit]
        batch_lookup = {b["id"]: b for b in batches}
        for item in top[:25]:
            b = batch_lookup[item["batch_id"]]
            item["forecast_series"] = self._forecasting.build_stock_trajectory(
                batch_id=b["id"],
                current_stock=item["usable_stock"],
                safety_stock=item["safety_stock"],
                fallback_daily=float(b["average_daily_consumption"]),
                horizon_days=horizon_days,
                series=series_map.get(b["id"]),
            )
        return top
