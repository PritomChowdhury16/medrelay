from __future__ import annotations

from typing import Any, Dict, List

from app.core.exceptions import ResourceNotFoundError
from app.core.security import DemoActor
from app.repositories.base import MedRelayRepository
from app.schemas.operations import SimulationRequest
from app.services.audit_service import AuditService
from app.services.inventory_service import (
    compute_days_of_stock,
    compute_days_until_expiry,
)
from app.services.stockout_service import classify_stockout_risk


class SimulationService:
    """
    Isolated What-If supply-chain simulation engine.
    Guarantees that running simulations NEVER modifies actual repository inventory.
    """

    def __init__(self, repo: MedRelayRepository, audit: AuditService) -> None:
        self._repo = repo
        self._audit = audit

    def run_simulation(self, payload: SimulationRequest, actor: DemoActor) -> Dict[str, Any]:
        med = self._repo.get_medicine(payload.medicine_id)
        if not med:
            raise ResourceNotFoundError("Medicine", payload.medicine_id)
        fac = self._repo.get_facility(payload.facility_id)
        if not fac:
            raise ResourceNotFoundError("Facility", payload.facility_id)

        batches = self._repo.list_batches()
        target_batch = next(
            (
                b
                for b in batches
                if b["medicine_id"] == payload.medicine_id and b["facility_id"] == payload.facility_id
            ),
            None,
        )
        if target_batch is None:
            target_batch = next((b for b in batches if b["medicine_id"] == payload.medicine_id), None)

        base_qty = (
            int(payload.starting_inventory_override)
            if payload.starting_inventory_override is not None
            else (int(target_batch["available_quantity"]) if target_batch else 25)
        )
        base_daily = float(target_batch["average_daily_consumption"]) if target_batch else 2.5
        safety_stock = int(target_batch["minimum_safety_stock"]) if target_batch else 25
        base_lead = int(target_batch["lead_time_days"]) if target_batch else int(med["default_lead_time_days"])

        effective_daily = max(
            0.2,
            round(
                base_daily
                * (1.0 + payload.demand_increase_pct / 100.0)
                * payload.consumption_multiplier,
                2,
            ),
        )
        effective_lead = base_lead + payload.supplier_delay_days

        # Calculate available usable network surplus from other facilities (never expired)
        network_surplus = sum(
            max(0, int(b["available_quantity"]) - int(b["minimum_safety_stock"]))
            for b in batches
            if b["medicine_id"] == payload.medicine_id
            and b["facility_id"] != payload.facility_id
            and compute_days_until_expiry(b["expiry_date"]) >= 3
        )

        # Apply incoming supply reduction factor to simulated replenishment capacity
        supply_factor = max(0.0, 1.0 - payload.incoming_supply_reduction_pct / 100.0)
        target_21d_need = int(round(effective_daily * 21.0 + safety_stock))
        shortfall = max(0, target_21d_need - base_qty)
        transfer_units = (
            min(shortfall, int(network_surplus * 0.75 * max(0.25, supply_factor)))
            if payload.redistribution_enabled
            else 0
        )

        baseline_days = compute_days_of_stock(base_qty, base_daily)
        days_without = compute_days_of_stock(base_qty, effective_daily)
        days_with = compute_days_of_stock(base_qty + transfer_units, effective_daily)

        timeline: List[Dict[str, Any]] = []
        stock_without = float(base_qty)
        stock_with = float(base_qty)

        for d in range(0, 31):
            if d > 0:
                day_burn = effective_daily * (1.8 if payload.sudden_spike_day == d else 1.0)
                stock_without = max(0.0, round(stock_without - day_burn, 1))
                arrival = float(transfer_units) if d == 2 and transfer_units > 0 else 0.0
                stock_with = max(0.0, round(stock_with + arrival - day_burn, 1))
            timeline.append(
                {
                    "day": f"D+{d}",
                    "without_intervention": stock_without,
                    "with_intervention": stock_with,
                    "safety_stock": safety_stock,
                }
            )

        day14_without = timeline[14]["without_intervention"]
        day14_with = timeline[14]["with_intervention"]
        risk_without = classify_stockout_risk(days_without, effective_lead)
        risk_with = classify_stockout_risk(days_with, effective_lead)

        remaining_gap = max(
            0, int(round(effective_daily * effective_lead + safety_stock - (base_qty + transfer_units)))
        )
        recommended_proc = (
            int(round(remaining_gap + effective_daily * 14))
            if remaining_gap > 0
            else 0
        )

        if not payload.redistribution_enabled:
            feasibility = "Redistribution disabled in simulation parameters; facility relies solely on external supplier orders."
        elif transfer_units > 0:
            feasibility = (
                f"Simulated transfer of {transfer_units} units from network surplus extends coverage "
                f"from {days_without}d to {days_with}d while preserving source safety stock."
            )
        elif network_surplus <= 0:
            feasibility = "Infeasible: no qualifying non-expired network surplus available."
        else:
            feasibility = "Not needed: starting stock covers simulated demand window."

        procurement_imp = (
            f"Expedited order of ~{recommended_proc} {med['unit']} recommended to absorb {effective_lead}-day lead time "
            f"(+{payload.supplier_delay_days}d delay, {payload.incoming_supply_reduction_pct}% supply cut)."
            if recommended_proc > 0
            else f"Current buffer handles simulated {effective_lead}-day replenishment cycle."
        )

        expiry_note = (
            f"Batch expiry {target_batch['expiry_date']}: higher burn ({effective_daily}/day) accelerates turnover and reduces wastage risk."
            if target_batch
            else "No batch expiry risk modeled."
        )

        self._audit.record_event(
            action="Executed What-If Simulation",
            entity_type="Simulation",
            entity_id=f"SIM-{payload.medicine_id}-{payload.facility_id}",
            user_role=actor.role.value,
            actor_name=actor.name,
            affected_facility=fac["short_name"],
            related_medicine=f"{med['name']} ({med['id']})",
            previous_state=f"Baseline {baseline_days}d cover",
            new_state=f"Simulated: {days_without}d (no action) vs {days_with}d (with action)",
            decision_reason=(
                f"Demand {payload.demand_increase_pct:+.0f}%, delay +{payload.supplier_delay_days}d, "
                f"redistribution={'ON' if payload.redistribution_enabled else 'OFF'}."
            ),
        )

        result = {
            "medicine_id": med["id"],
            "medicine_name": med["name"],
            "facility_id": fac["id"],
            "facility_name": fac["short_name"],
            "baseline_days_of_stock": baseline_days,
            "simulated_days_without_intervention": days_without,
            "simulated_days_with_intervention": days_with,
            "projected_stock_day14_without": day14_without,
            "projected_stock_day14_with": day14_with,
            "shortage_risk_without": risk_without,
            "shortage_risk_with": risk_with,
            "recommended_transfer_units": transfer_units,
            "recommended_procurement_units": recommended_proc,
            "expiry_outcome_note": expiry_note,
            "redistribution_feasibility": feasibility,
            "procurement_implication": procurement_imp,
            "timeline": timeline,
            "is_simulated": True,
            "inventory_modified": False,
        }
        if hasattr(self._repo, "record_simulation_run"):
            self._repo.record_simulation_run(  # type: ignore[attr-defined]
                simulation_name=f"What-If {med['id']} @ {fac['id']}",
                facility_code=fac["id"],
                medicine_code=med["id"],
                scenario_type="demand_delay_redistribution",
                input_parameters=payload.model_dump(),
                projected_results={
                    "baseline_days_of_stock": baseline_days,
                    "simulated_days_without_intervention": days_without,
                    "simulated_days_with_intervention": days_with,
                    "recommended_transfer_units": transfer_units,
                    "recommended_procurement_units": recommended_proc,
                },
                created_by=actor.name,
            )
        return result
