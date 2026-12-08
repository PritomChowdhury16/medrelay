from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.repositories.base import MedRelayRepository
from app.services.inventory_service import classify_expiry_status, compute_days_until_expiry


class ExpiryService:
    def __init__(self, repo: MedRelayRepository) -> None:
        self._repo = repo

    def list_expiry_alerts(
        self,
        *,
        within_days: Optional[int] = None,
        expired_only: bool = False,
        facility_id: Optional[str] = None,
        medicine_id: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        batches = self._repo.list_batches()
        med_map = {m["id"]: m for m in self._repo.list_medicines()}
        fac_map = {f["id"]: f for f in self._repo.list_facilities()}
        items: List[Dict[str, Any]] = []

        for b in batches:
            if facility_id and facility_id != "ALL" and b["facility_id"] != facility_id:
                continue
            if medicine_id and medicine_id != "ALL" and b["medicine_id"] != medicine_id:
                continue

            days_left = compute_days_until_expiry(b["expiry_date"])
            if expired_only and days_left >= 0:
                continue
            if within_days is not None and not expired_only:
                if days_left > within_days:
                    continue

            med = med_map.get(b["medicine_id"])
            fac = fac_map.get(b["facility_id"])
            qty = int(b["available_quantity"])
            daily = float(b["average_daily_consumption"])

            is_expired = days_left < 0
            transfer_eligible = (not is_expired) and qty > 0
            projected_used = int(round(daily * days_left)) if days_left > 0 else 0
            potential_wastage = qty if is_expired else max(0, qty - projected_used)
            unit_cost = float(med["unit_reference_cost"]) if med else 10.0
            wastage_value = round(potential_wastage * unit_cost, 2)

            if is_expired:
                explanation = (
                    f"Batch expired {abs(days_left)} days ago ({b['expiry_date']}). "
                    "Transfer is strictly blocked; quarantine and log disposal."
                )
            elif potential_wastage > 0:
                explanation = (
                    f"At {daily}/day consumption, facility uses ~{projected_used} units in {days_left} days, "
                    f"leaving ~{potential_wastage} units exposed to expiry wastage unless FEFO-reallocated."
                )
            else:
                explanation = (
                    f"Local burn ({daily}/day) is expected to consume all {qty} units before {b['expiry_date']}."
                )

            items.append(
                {
                    "batch_id": b["id"],
                    "batch_number": b["batch_number"],
                    "medicine_id": b["medicine_id"],
                    "medicine_name": med["name"] if med else b["medicine_id"],
                    "facility_id": b["facility_id"],
                    "facility_name": fac["short_name"] if fac else b["facility_id"],
                    "available_quantity": qty,
                    "unit": b["unit"],
                    "expiry_date": b["expiry_date"],
                    "days_until_expiry": days_left,
                    "expiry_status": classify_expiry_status(b["expiry_date"]),
                    "fefo_priority_rank": None,
                    "transfer_eligible": transfer_eligible,
                    "projected_consumed_before_expiry": projected_used,
                    "potential_wastage_units": potential_wastage,
                    "estimated_wastage_value": wastage_value,
                    "wastage_explanation": explanation,
                    "is_demo_data": True,
                }
            )

        # Sort chronologically (expired first, then FEFO earliest expiry)
        items.sort(key=lambda x: x["days_until_expiry"])

        # Assign FEFO rank strictly to usable non-expired batches
        rank = 1
        for item in items:
            if item["transfer_eligible"]:
                item["fefo_priority_rank"] = rank
                rank += 1

        return items[:limit]

    def get_summary(self) -> Dict[str, Any]:
        alerts = self.list_expiry_alerts(within_days=None, limit=5000)
        expired = [a for a in alerts if a["days_until_expiry"] < 0]
        within_7 = [a for a in alerts if 0 <= a["days_until_expiry"] <= 7]
        within_30 = [a for a in alerts if 0 <= a["days_until_expiry"] <= 30]
        within_60 = [a for a in alerts if 0 <= a["days_until_expiry"] <= 60]

        recoverable = sum(a["potential_wastage_units"] for a in within_30 if a["transfer_eligible"])
        exposure_usd = round(sum(a["estimated_wastage_value"] for a in alerts if a["days_until_expiry"] <= 60), 2)

        return {
            "already_expired_batches": len(expired),
            "expiring_within_7_days": len(within_7),
            "expiring_within_30_days": len(within_30),
            "expiring_within_60_days": len(within_60),
            "potentially_recoverable_units": recoverable,
            "estimated_wastage_exposure_usd": exposure_usd,
            "fefo_policy_note": "FEFO prioritizes non-expired batches closest to expiry. Expired lots are never eligible for transfer.",
            "is_demo_data": True,
        }
