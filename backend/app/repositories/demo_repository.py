from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Dict, List, Optional
import uuid
import numpy as np

from app.config import get_settings
from app.data.seed_data import (
    DEMO_REFERENCE_DATE,
    build_synthetic_facilities,
    build_synthetic_medicines,
    build_synthetic_suppliers,
    generate_synthetic_batches_and_consumption,
)
from app.repositories.base import MedRelayRepository


class SeededDemoRepository(MedRelayRepository):
    """
    Thread-safe in-memory seeded repository for Phase 1 demonstration.
    Seeds 10 facilities, 30 medicines, 20 suppliers, 1,000 batches, and
    90,000 daily consumption records.
    """

    def __init__(self, seed: Optional[int] = None) -> None:
        self._lock = RLock()
        settings = get_settings()
        use_seed = seed if seed is not None else settings.SYNTHETIC_RANDOM_SEED

        self._facilities: Dict[str, Dict[str, Any]] = {
            f["id"]: f for f in build_synthetic_facilities()
        }
        self._medicines: Dict[str, Dict[str, Any]] = {
            m["id"]: m for m in build_synthetic_medicines()
        }
        self._suppliers: Dict[str, Dict[str, Any]] = {
            s["id"]: s for s in build_synthetic_suppliers()
        }

        batches_list, consumption_map = generate_synthetic_batches_and_consumption(
            list(self._facilities.values()),
            list(self._medicines.values()),
            seed=use_seed,
        )
        self._batches: Dict[str, Dict[str, Any]] = {b["id"]: b for b in batches_list}
        self._consumption: Dict[str, np.ndarray] = consumption_map

        self._proposals: Dict[str, Dict[str, Any]] = {}
        self._procurement_plans: Dict[str, Dict[str, Any]] = {}
        self._decisions: Dict[str, Dict[str, Any]] = {}
        self._audit_logs: List[Dict[str, Any]] = []
        self._notifications: List[Dict[str, Any]] = []
        self._profiles: Dict[str, Dict[str, Any]] = {}

        self._seed_initial_workflows()
        self._seed_initial_profiles()

    def _seed_initial_workflows(self) -> None:
        self._proposals = {
            "RED-2026-001": {
                "id": "RED-2026-001",
                "medicine_id": "MED-X01",
                "batch_id": "BAT-1002",
                "batch_number": "MX-2026-B14",
                "expiry_date": self._batches["BAT-1002"]["expiry_date"],
                "source_facility_id": "FAC-B",
                "destination_facility_id": "FAC-A",
                "proposed_quantity": 35,
                "source_stock_before": 100,
                "source_stock_after": 65,
                "source_safety_stock": 22,
                "destination_stock_before": 5,
                "destination_stock_after": 40,
                "destination_daily_demand": 2.5,
                "estimated_travel_hours": 1.2,
                "distance_km": 14.0,
                "priority": "Critical",
                "status": "Pending Approval",
                "reason_for_recommendation": (
                    "Facility A holds 5 vials (~2.0 days coverage) while Facility B holds "
                    "100 vials from batch MX-2026-B14 expiring in 22 days."
                ),
                "expected_benefit": (
                    "Extends Facility A coverage from 2.0 to 16.0 days while preserving "
                    "Facility B safety stock (65 >= 22) and reducing expiry wastage."
                ),
                "safety_validation": {
                    "passed": True,
                    "source_safety_stock_preserved": True,
                    "batch_non_expired": True,
                    "sufficient_shelf_life": True,
                    "destination_at_risk": True,
                    "no_conflicting_transfer": True,
                    "checks": [
                        "Source remaining stock (65) >= source safety stock (22)",
                        "Batch MX-2026-B14 is non-expired with 22 days remaining shelf life",
                        "Destination Facility A is at Critical stockout risk (2.0 days left)",
                        "Transit duration (1.2h) is feasible before projected stockout",
                    ],
                    "verification_conditions": [
                        "Confirm physical lot integrity at Facility B pharmacy before dispatch",
                        "Verify courier manifest at Facility A receiving dock",
                    ],
                },
                "explainability": {
                    "problem_detected": "Facility A faces imminent stockout of Medicine X within 2.0 days.",
                    "supporting_data_points": [
                        "Facility A stock: 5 vials (2.5 vials/day consumption)",
                        "Facility B stock: 100 vials (1.8 vials/day consumption, expires in 22 days)",
                        "Facility C stock: 20 vials (1.4 vials/day, near 16-unit safety stock)",
                    ],
                    "why_recommended": "FEFO reallocation recovers near-expiry surplus from Facility B without risking source coverage.",
                    "alternatives_considered": [
                        "Facility D (Hub): 140 vials available, longer shelf life; reserved as backup.",
                        "Facility C: Excluded because transferring would violate its 16-unit safety stock.",
                    ],
                    "possible_risks": [
                        "Courier delay could narrow Facility A's 48-hour buffer.",
                        "Unverified lot damage during transit requires dock check.",
                    ],
                    "if_ignored_impact": "Facility A is projected to hit zero usable stock in 2 days and Facility B risks ~60 unused expired units.",
                },
                "alternatives": [
                    {
                        "facility_id": "FAC-D",
                        "facility_name": "Facility D (Hub)",
                        "available_quantity": 140,
                        "distance_km": 21.0,
                        "travel_hours": 1.8,
                        "note": "Longer expiry reserve; keeps hub buffer intact if Facility B FEFO moves first.",
                    },
                    {
                        "facility_id": "FAC-C",
                        "facility_name": "Facility C",
                        "available_quantity": 20,
                        "distance_km": 12.0,
                        "travel_hours": 1.0,
                        "note": "Not eligible: near 16-unit safety stock floor.",
                    },
                ],
                "created_at": f"{DEMO_REFERENCE_DATE}T14:20:00Z",
                "updated_at": f"{DEMO_REFERENCE_DATE}T14:20:00Z",
                "is_demo_data": True,
            },
            "RED-2026-002": {
                "id": "RED-2026-002",
                "medicine_id": "MED-005",
                "batch_id": "BAT-1008",
                "batch_number": "INS-26-E19",
                "expiry_date": self._batches["BAT-1008"]["expiry_date"],
                "source_facility_id": "FAC-E",
                "destination_facility_id": "FAC-F",
                "proposed_quantity": 40,
                "source_stock_before": 145,
                "source_stock_after": 105,
                "source_safety_stock": 36,
                "destination_stock_before": 12,
                "destination_stock_after": 52,
                "destination_daily_demand": 2.4,
                "estimated_travel_hours": 1.9,
                "distance_km": 26.0,
                "priority": "Critical",
                "status": "Pending Approval",
                "reason_for_recommendation": (
                    "Facility F has 5.0 days of Insulin Glargine remaining against a 10-day lead time; "
                    "Facility E holds 145 pens expiring in 18 days."
                ),
                "expected_benefit": "Lifts Facility F to 21.7 days coverage and avoids cold-chain wastage at Facility E.",
                "safety_validation": {
                    "passed": True,
                    "source_safety_stock_preserved": True,
                    "batch_non_expired": True,
                    "sufficient_shelf_life": True,
                    "destination_at_risk": True,
                    "no_conflicting_transfer": True,
                    "checks": [
                        "Source remaining stock (105) >= safety stock (36)",
                        "Batch INS-26-E19 non-expired (18 days remaining)",
                        "Destination Facility F critical risk (5.0 days left)",
                    ],
                    "verification_conditions": [
                        "Requires validated 2–8°C insulated courier container",
                        "Confirm backup refrigerator capacity at Facility F",
                    ],
                },
                "explainability": {
                    "problem_detected": "Facility F Insulin Glargine stock covers 5.0 days while replenishment lead time is 10 days.",
                    "supporting_data_points": [
                        "Facility F stock: 12 pens (2.4/day)",
                        "Facility E stock: 145 pens (expiring in 18 days)",
                    ],
                    "why_recommended": "Cold-chain FEFO transfer prevents wastage of ~94 pens at Facility E.",
                    "alternatives_considered": ["Emergency procurement (3-day lead time, ambient-only carrier not certified)."],
                    "possible_risks": ["Temperature excursion if passive cold pack is not monitored."],
                    "if_ignored_impact": "Facility F risks stockout in 5 days while Facility E discards expired pens.",
                },
                "alternatives": [],
                "created_at": f"{DEMO_REFERENCE_DATE}T13:10:00Z",
                "updated_at": f"{DEMO_REFERENCE_DATE}T13:10:00Z",
                "is_demo_data": True,
            },
            "RED-2026-003": {
                "id": "RED-2026-003",
                "medicine_id": "MED-004",
                "batch_id": "BAT-1006",
                "batch_number": "EPI-26-D08",
                "expiry_date": self._batches["BAT-1006"]["expiry_date"],
                "source_facility_id": "FAC-D",
                "destination_facility_id": "FAC-G",
                "proposed_quantity": 55,
                "source_stock_before": 165,
                "source_stock_after": 110,
                "source_safety_stock": 35,
                "destination_stock_before": 14,
                "destination_stock_after": 69,
                "destination_daily_demand": 3.6,
                "estimated_travel_hours": 0.9,
                "distance_km": 9.0,
                "priority": "Critical",
                "status": "Pending Approval",
                "reason_for_recommendation": "Facility G trauma bay demand rose to 3.6/day (3.9 days left); Central Hub holds 165 units.",
                "expected_benefit": "Extends Facility G to 19.2 days coverage in under 1 hour transit.",
                "safety_validation": {
                    "passed": True,
                    "source_safety_stock_preserved": True,
                    "batch_non_expired": True,
                    "sufficient_shelf_life": True,
                    "destination_at_risk": True,
                    "no_conflicting_transfer": True,
                    "checks": [
                        "Source remaining (110) >= safety stock (35)",
                        "Batch shelf life > 200 days",
                        "Short 9 km corridor transfer",
                    ],
                    "verification_conditions": ["Confirm emergency formulary sign-off at Facility G"],
                },
                "explainability": {
                    "problem_detected": "Facility G Epinephrine supply falls below 4 days of stock.",
                    "supporting_data_points": ["Facility G: 14 ampoules (3.6/day)", "Central Hub D: 165 ampoules"],
                    "why_recommended": "Central Hub reserve can immediately bridge the 11-day supplier lead time.",
                    "alternatives_considered": ["Direct supplier order (takes 6–11 days)."],
                    "possible_risks": ["Continued demand surge above 4.5/day would require follow-up order."],
                    "if_ignored_impact": "Projected stockout at Facility G within 4 days.",
                },
                "alternatives": [],
                "created_at": f"{DEMO_REFERENCE_DATE}T11:45:00Z",
                "updated_at": f"{DEMO_REFERENCE_DATE}T11:45:00Z",
                "is_demo_data": True,
            },
        }

        self._procurement_plans = {
            "PROC-001": {
                "id": "PROC-001",
                "medicine_id": "MED-X01",
                "facility_id": "FAC-A",
                "current_usable_stock": 5,
                "safety_stock": 25,
                "forecasted_30d_demand": 75,
                "pending_procurement_units": 0,
                "lead_time_days": 9,
                "required_quantity": 95,
                "suggested_order_date": DEMO_REFERENCE_DATE,
                "estimated_stockout_date": "2026-12-08",
                "urgency": "Critical",
                "selected_supplier_id": "SUP-3",
                "status": "Recommended",
                "reason": "30-day demand (75) + safety stock (25) - current stock (5) = 95 units; note active redistribution RED-2026-001 covers 35 units.",
                "covered_by_redistribution": True,
                "is_demo_data": True,
            },
            "PROC-002": {
                "id": "PROC-002",
                "medicine_id": "MED-004",
                "facility_id": "FAC-G",
                "current_usable_stock": 14,
                "safety_stock": 42,
                "forecasted_30d_demand": 108,
                "pending_procurement_units": 0,
                "lead_time_days": 11,
                "required_quantity": 136,
                "suggested_order_date": DEMO_REFERENCE_DATE,
                "estimated_stockout_date": "2026-12-10",
                "urgency": "Critical",
                "selected_supplier_id": "SUP-1",
                "status": "Recommended",
                "reason": "Rising trauma consumption (3.6/day) requires 108 units over 30d plus 42-unit safety floor.",
                "covered_by_redistribution": True,
                "is_demo_data": True,
            },
            "PROC-003": {
                "id": "PROC-003",
                "medicine_id": "MED-006",
                "facility_id": "FAC-C",
                "current_usable_stock": 48,
                "safety_stock": 120,
                "forecasted_30d_demand": 420,
                "pending_procurement_units": 0,
                "lead_time_days": 5,
                "required_quantity": 492,
                "suggested_order_date": DEMO_REFERENCE_DATE,
                "estimated_stockout_date": "2026-12-09",
                "urgency": "Critical",
                "selected_supplier_id": "SUP-1",
                "status": "Recommended",
                "reason": "High infusion throughput (14 bags/day) depletes stock in 3.4 days vs 5-day supplier lead time.",
                "covered_by_redistribution": False,
                "is_demo_data": True,
            },
        }

        self._decisions = {
            "DEC-901": {
                "id": "DEC-901",
                "title": "Urgent FEFO Redistribution: Medicine X to Facility A",
                "category": "Redistribution",
                "medicine_id": "MED-X01",
                "source_facility_id": "FAC-B",
                "destination_facility_id": "FAC-A",
                "proposed_action": "Transfer 35 vials from Facility B (Batch MX-2026-B14) to Facility A",
                "risk_level": "Critical",
                "evidence_status": "Rule-Validated (Demo)",
                "evidence_points": [
                    "Facility A stock at 5 vials (2.0 days remaining at 2.5 vials/day)",
                    "Facility B holds 100 vials expiring in 22 days",
                    "Prevents potential wastage at Facility B while averting stockout at Facility A",
                ],
                "constraints_checked": [
                    "Source retains 65 vials (>= 22 safety stock)",
                    "Batch non-expired (22 days remaining shelf life)",
                    "1.2h transit feasible within 48h stockout window",
                ],
                "expected_operational_impact": "Extends Facility A coverage from 2.0 to 16.0 days (simulated).",
                "required_approval_role": "Facility Manager or Admin",
                "explainability": self._proposals["RED-2026-001"]["explainability"],
                "calculation_summary": {
                    "formula": "Safe Transfer = min(Dest_14d_Gap, Source_Available - Source_Safety_Stock)",
                    "inputs": [
                        {"label": "Facility A Stock", "value": "5 vials"},
                        {"label": "Facility A 14d Target + Safety", "value": "40 vials"},
                        {"label": "Facility B Available", "value": "100 vials"},
                        {"label": "Facility B Safety Floor", "value": "22 vials"},
                    ],
                    "output": "35 vials recommended (leaves 65 at Facility B)",
                },
                "status": "Pending Approval",
                "created_at": f"{DEMO_REFERENCE_DATE}T14:25:00Z",
                "is_demo_data": True,
            },
            "DEC-902": {
                "id": "DEC-902",
                "title": "Quarantine & Disposal Alert: Expired Vaccine Lots",
                "category": "Expiry Mitigation",
                "medicine_id": "MED-022",
                "source_facility_id": None,
                "destination_facility_id": "FAC-H",
                "proposed_action": "Isolate 18 expired doses (Batch ROT-25-H01) and block from all transfer routing",
                "risk_level": "High",
                "evidence_status": "Rule-Validated (Demo)",
                "evidence_points": [
                    "Batch ROT-25-H01 expired 8 days ago (2026-11-28)",
                    "Safety policy enforces zero redistribution of expired stock",
                ],
                "constraints_checked": [
                    "Transfer eligibility blocked automatically by expiry date check",
                    "Quarantine workflow flagged for dispensary supervisor",
                ],
                "expected_operational_impact": "Prevents distribution of expired biologics.",
                "required_approval_role": "Facility Manager or Admin",
                "explainability": {
                    "problem_detected": "Batch ROT-25-H01 at Facility H is past its expiry date.",
                    "supporting_data_points": ["Expiry date: 2026-11-28", "Remaining stock: 18 doses"],
                    "why_recommended": "Expired medicine must be quarantined and never transferred.",
                    "alternatives_considered": ["Transfer excluded strictly by expiry guardrails."],
                    "possible_risks": ["Accidental dispensing if left in active shelf bins."],
                    "if_ignored_impact": "Compliance failure and potential waste-tracking discrepancy.",
                },
                "calculation_summary": {
                    "formula": "Days_Until_Expiry = Expiry_Date - Reference_Date",
                    "inputs": [
                        {"label": "Expiry Date", "value": "2026-11-28"},
                        {"label": "Reference Date", "value": DEMO_REFERENCE_DATE},
                    ],
                    "output": "-8 days (Expired — Quarantine only)",
                },
                "status": "Pending Approval",
                "created_at": f"{DEMO_REFERENCE_DATE}T10:05:00Z",
                "is_demo_data": True,
            },
        }

        self._audit_logs = [
            {
                "id": "AUD-501",
                "timestamp": f"{DEMO_REFERENCE_DATE}T14:20:00Z",
                "action": "Generated Transfer Proposal RED-2026-001",
                "entity_type": "RedistributionProposal",
                "entity_id": "RED-2026-001",
                "user_role": "System Simulation Engine",
                "actor_name": "MedRelay Demo Ruleset",
                "affected_facility": "Facility A / Facility B",
                "related_medicine": "Medicine X (MED-X01)",
                "previous_state": "No active transfer plan",
                "new_state": "Pending Approval (35 vials)",
                "decision_reason": "Facility A dropped below 3-day critical threshold while Facility B batch nears 22-day expiry.",
                "is_demo_data": True,
            },
            {
                "id": "AUD-502",
                "timestamp": f"{DEMO_REFERENCE_DATE}T11:45:00Z",
                "action": "Flagged Critical Stockout Risk",
                "entity_type": "InventoryBatch",
                "entity_id": "BAT-1005",
                "user_role": "System Analytics",
                "actor_name": "MedRelay Demo Ruleset",
                "affected_facility": "Facility G",
                "related_medicine": "Epinephrine Auto-Dose Ampoule (MED-004)",
                "previous_state": "Low Stock",
                "new_state": "Critical Risk (3.9 days)",
                "decision_reason": "Recent trauma demand trend increased above baseline.",
                "is_demo_data": True,
            },
        ]

        self._notifications = [
            {
                "id": "NOTIF-1",
                "title": "Critical Stockout: Medicine X at Facility A",
                "description": "5 vials remaining (~2.0 days). FEFO transfer proposal RED-2026-001 pending approval.",
                "severity": "Critical",
                "timestamp": f"{DEMO_REFERENCE_DATE}T14:20:00Z",
                "read": False,
                "target_route": "/redistribution",
                "is_demo_data": True,
            },
            {
                "id": "NOTIF-2",
                "title": "Expiry Alert: Batch ENX-26-I08 (6 days)",
                "description": "32 syringes of Enoxaparin Sodium at Facility I expire on Dec 12.",
                "severity": "Critical",
                "timestamp": f"{DEMO_REFERENCE_DATE}T12:10:00Z",
                "read": False,
                "target_route": "/expiry",
                "is_demo_data": True,
            },
            {
                "id": "NOTIF-3",
                "title": "Expired Stock Quarantined at Facility H",
                "description": "18 doses of Batch ROT-25-H01 blocked from transfer routing.",
                "severity": "Moderate",
                "timestamp": f"{DEMO_REFERENCE_DATE}T10:05:00Z",
                "read": False,
                "target_route": "/expiry",
                "is_demo_data": True,
            },
        ]

    # --- Catalog lookups ---
    def list_facilities(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._facilities.values()]

    def get_facility(self, facility_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            f = self._facilities.get(facility_id)
            return deepcopy(f) if f else None

    def list_medicines(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._medicines.values()]

    def get_medicine(self, medicine_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            m = self._medicines.get(medicine_id)
            return deepcopy(m) if m else None

    def list_suppliers(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._suppliers.values()]

    def get_supplier(self, supplier_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            s = self._suppliers.get(supplier_id)
            return deepcopy(s) if s else None

    # --- Inventory Batches ---
    def list_batches(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._batches.values()]

    def get_batch(self, batch_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            b = self._batches.get(batch_id)
            return deepcopy(b) if b else None

    def add_batch(self, batch: Dict[str, Any], consumption_series: np.ndarray) -> Dict[str, Any]:
        with self._lock:
            self._batches[batch["id"]] = deepcopy(batch)
            self._consumption[batch["id"]] = consumption_series.astype(np.float32)
            return deepcopy(batch)

    def update_batch(self, batch_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with self._lock:
            existing = self._batches.get(batch_id)
            if not existing:
                return None
            existing.update(updates)
            return deepcopy(existing)

    def delete_batch(self, batch_id: str) -> bool:
        with self._lock:
            if batch_id not in self._batches:
                return False
            del self._batches[batch_id]
            self._consumption.pop(batch_id, None)
            return True

    def get_consumption_series(self, batch_id: str) -> np.ndarray:
        with self._lock:
            arr = self._consumption.get(batch_id)
            if arr is None:
                return np.zeros(0, dtype=np.float32)
            return arr.copy()

    # --- Proposals ---
    def list_proposals(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._proposals.values()]

    def get_proposal(self, proposal_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            p = self._proposals.get(proposal_id)
            return deepcopy(p) if p else None

    def save_proposal(self, proposal: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._proposals[proposal["id"]] = deepcopy(proposal)
            return deepcopy(proposal)

    # --- Procurement ---
    def list_procurement_plans(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._procurement_plans.values()]

    def get_procurement_plan(self, plan_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            p = self._procurement_plans.get(plan_id)
            return deepcopy(p) if p else None

    def save_procurement_plan(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._procurement_plans[plan["id"]] = deepcopy(plan)
            return deepcopy(plan)

    # --- Decisions ---
    def list_decisions(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._decisions.values()]

    def get_decision(self, decision_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            d = self._decisions.get(decision_id)
            return deepcopy(d) if d else None

    def save_decision(self, decision: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._decisions[decision["id"]] = deepcopy(decision)
            return deepcopy(decision)

    # --- Audit & Notifications ---
    def list_audit_logs(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._audit_logs]

    def append_audit_log(self, log: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            self._audit_logs.insert(0, deepcopy(log))
            return deepcopy(log)

    def list_notifications(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [deepcopy(v) for v in self._notifications]

    def mark_notification_read(self, notification_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for item in self._notifications:
                if item["id"] == notification_id:
                    item["read"] = True
                    return deepcopy(item)
            return None

    def mark_all_notifications_read(self) -> None:
        with self._lock:
            for item in self._notifications:
                item["read"] = True

    def _seed_initial_profiles(self) -> None:
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        self._profiles = {
            str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.admin")): {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.admin")),
                "email": "admin.demo@medrelay.invalid",
                "full_name": "Dr. Elena Vance (Demo)",
                "role": "Admin",
                "assigned_facility_id": None,
                "auth_provider": "seeded_demo",
                "email_verified": True,
                "password_hash": None,
                "verification_token_hash": None,
                "verification_expires_at": None,
                "reset_token_hash": None,
                "reset_expires_at": None,
                "last_sign_in_at": None,
                "is_active": True,
                "created_at": now_iso,
                "updated_at": now_iso,
            },
            str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.manager.fac-a")): {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.manager.fac-a")),
                "email": "manager.fac-a@medrelay.invalid",
                "full_name": "Marcus Lin — Facility A Lead (Demo)",
                "role": "Facility Manager",
                "assigned_facility_id": "FAC-A",
                "auth_provider": "seeded_demo",
                "email_verified": True,
                "password_hash": None,
                "verification_token_hash": None,
                "verification_expires_at": None,
                "reset_token_hash": None,
                "reset_expires_at": None,
                "last_sign_in_at": None,
                "is_active": True,
                "created_at": now_iso,
                "updated_at": now_iso,
            },
            str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.viewer")): {
                "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "medrelay.profile.viewer")),
                "email": "viewer.demo@medrelay.invalid",
                "full_name": "Audit Viewer (Demo)",
                "role": "Viewer",
                "assigned_facility_id": None,
                "auth_provider": "seeded_demo",
                "email_verified": True,
                "password_hash": None,
                "verification_token_hash": None,
                "verification_expires_at": None,
                "reset_token_hash": None,
                "reset_expires_at": None,
                "last_sign_in_at": None,
                "is_active": True,
                "created_at": now_iso,
                "updated_at": now_iso,
            },
        }

    # --- Profiles & Auth ---
    def list_profiles(self) -> List[Dict[str, Any]]:
        with self._lock:
            return sorted(
                [deepcopy(p) for p in self._profiles.values()],
                key=lambda p: (p["created_at"], p["email"] or ""),
            )

    def get_profile_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            p = self._profiles.get(str(user_id))
            return deepcopy(p) if p else None

    def get_profile_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        norm = email.strip().lower()
        with self._lock:
            for p in self._profiles.values():
                if (p.get("email") or "").lower() == norm:
                    return deepcopy(p)
            return None

    def get_profile_by_verification_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for p in self._profiles.values():
                if p.get("verification_token_hash") == token_hash:
                    return deepcopy(p)
            return None

    def get_profile_by_reset_token_hash(self, token_hash: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            for p in self._profiles.values():
                if p.get("reset_token_hash") == token_hash:
                    return deepcopy(p)
            return None

    def upsert_supabase_profile(
        self,
        *,
        user_id: str,
        email: str,
        full_name: str,
        auth_provider: str,
        email_verified: bool,
    ) -> Dict[str, Any]:
        norm_email = email.strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with self._lock:
            existing = self._profiles.get(str(user_id))
            if existing:
                existing["email"] = norm_email or existing["email"]
                existing["email_verified"] = bool(existing["email_verified"] or email_verified)
                existing["auth_provider"] = auth_provider or existing["auth_provider"]
                existing["last_sign_in_at"] = now_iso
                existing["updated_at"] = now_iso
                return deepcopy(existing)
            # Always force default Viewer role for newly authenticated users
            created = {
                "id": str(user_id),
                "email": norm_email,
                "full_name": full_name[:160] or norm_email.split("@")[0],
                "role": "Viewer",
                "assigned_facility_id": None,
                "auth_provider": auth_provider or "email",
                "email_verified": bool(email_verified),
                "password_hash": None,
                "verification_token_hash": None,
                "verification_expires_at": None,
                "reset_token_hash": None,
                "reset_expires_at": None,
                "last_sign_in_at": now_iso,
                "is_active": True,
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            self._profiles[str(user_id)] = created
            return deepcopy(created)

    def create_local_profile(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        verification_token_hash: Optional[str],
        verification_expires_at: Optional[str],
    ) -> Dict[str, Any]:
        norm_email = email.strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        new_id = str(uuid.uuid4())
        with self._lock:
            created = {
                "id": new_id,
                "email": norm_email,
                "full_name": full_name[:160],
                "role": "Viewer",
                "assigned_facility_id": None,
                "auth_provider": "email",
                "email_verified": False,
                "password_hash": password_hash,
                "verification_token_hash": verification_token_hash,
                "verification_expires_at": verification_expires_at,
                "reset_token_hash": None,
                "reset_expires_at": None,
                "last_sign_in_at": None,
                "is_active": True,
                "created_at": now_iso,
                "updated_at": now_iso,
            }
            self._profiles[new_id] = created
            return deepcopy(created)

    def update_profile_fields(self, user_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with self._lock:
            existing = self._profiles.get(str(user_id))
            if not existing:
                return None
            for k, v in updates.items():
                existing[k] = v
            existing["updated_at"] = now_iso
            return deepcopy(existing)
