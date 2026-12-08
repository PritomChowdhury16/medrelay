from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List
import numpy as np

DEMO_REFERENCE_DATE = "2026-12-06"
_REF_DATE = date(2026, 12, 6)


def _iso_offset(days: int) -> str:
    return (_REF_DATE + timedelta(days=days)).isoformat()


def build_synthetic_facilities() -> List[Dict[str, Any]]:
    return [
        {
            "id": "FAC-A",
            "name": "Facility A — Northgate District Hospital",
            "short_name": "Facility A",
            "type": "District Hospital",
            "region": "North Metro Sector",
            "address": "410 Harbor Ridge Ave, Demo District (Synthetic)",
            "latitude": 42.3876,
            "longitude": -71.0995,
            "bed_capacity": 240,
            "cold_chain_capable": True,
            "contact_role": "Chief Pharmacy Officer",
            "is_demo_data": True,
        },
        {
            "id": "FAC-B",
            "name": "Facility B — Harborview Regional Medical Center",
            "short_name": "Facility B",
            "type": "Regional Medical Center",
            "region": "Central Harbor Sector",
            "address": "1180 Bayview Parkway, Demo District (Synthetic)",
            "latitude": 42.3601,
            "longitude": -71.0589,
            "bed_capacity": 520,
            "cold_chain_capable": True,
            "contact_role": "Director of Inpatient Pharmacy",
            "is_demo_data": True,
        },
        {
            "id": "FAC-C",
            "name": "Facility C — Riverside Community Clinic",
            "short_name": "Facility C",
            "type": "Community Clinic",
            "region": "West River Sector",
            "address": "75 Riverbend Terrace, Demo District (Synthetic)",
            "latitude": 42.3662,
            "longitude": -71.1325,
            "bed_capacity": 65,
            "cold_chain_capable": True,
            "contact_role": "Clinic Supply Coordinator",
            "is_demo_data": True,
        },
        {
            "id": "FAC-D",
            "name": "Facility D — Central Logistics Pharmacy Hub",
            "short_name": "Facility D (Hub)",
            "type": "Central Pharmacy Hub",
            "region": "Central Depot Zone",
            "address": "900 Freight Corridor Rd, Demo District (Synthetic)",
            "latitude": 42.3489,
            "longitude": -71.0315,
            "bed_capacity": 0,
            "cold_chain_capable": True,
            "contact_role": "Regional Inventory Lead",
            "is_demo_data": True,
        },
        {
            "id": "FAC-E",
            "name": "Facility E — Southbridge General Hospital",
            "short_name": "Facility E",
            "type": "District Hospital",
            "region": "South Metro Sector",
            "address": "305 Southbridge Blvd, Demo District (Synthetic)",
            "latitude": 42.3182,
            "longitude": -71.0842,
            "bed_capacity": 310,
            "cold_chain_capable": True,
            "contact_role": "Clinical Supply Lead",
            "is_demo_data": True,
        },
        {
            "id": "FAC-F",
            "name": "Facility F — Oakridge Rural Health Station",
            "short_name": "Facility F",
            "type": "Community Clinic",
            "region": "Outer West Ridge",
            "address": "19 Pinecrest Lane, Demo District (Synthetic)",
            "latitude": 42.3985,
            "longitude": -71.1892,
            "bed_capacity": 40,
            "cold_chain_capable": False,
            "contact_role": "Dispensary Supervisor",
            "is_demo_data": True,
        },
        {
            "id": "FAC-G",
            "name": "Facility G — Eastbay Trauma & Acute Center",
            "short_name": "Facility G",
            "type": "Regional Medical Center",
            "region": "East Peninsula",
            "address": "640 Seaport Plaza, Demo District (Synthetic)",
            "latitude": 42.3744,
            "longitude": -71.0211,
            "bed_capacity": 410,
            "cold_chain_capable": True,
            "contact_role": "Emergency Formulary Manager",
            "is_demo_data": True,
        },
        {
            "id": "FAC-H",
            "name": "Facility H — Meadowbrook Outpatient Clinic",
            "short_name": "Facility H",
            "type": "Community Clinic",
            "region": "North-West Suburb",
            "address": "212 Meadowbrook Dr, Demo District (Synthetic)",
            "latitude": 42.4215,
            "longitude": -71.1412,
            "bed_capacity": 30,
            "cold_chain_capable": True,
            "contact_role": "Lead Pharmacist",
            "is_demo_data": True,
        },
        {
            "id": "FAC-I",
            "name": "Facility I — Bayside Maternal & Pediatric Unit",
            "short_name": "Facility I",
            "type": "District Hospital",
            "region": "South-East Coast",
            "address": "488 Shoreline Way, Demo District (Synthetic)",
            "latitude": 42.3095,
            "longitude": -71.0448,
            "bed_capacity": 190,
            "cold_chain_capable": True,
            "contact_role": "Pediatric Pharmacy Lead",
            "is_demo_data": True,
        },
        {
            "id": "FAC-J",
            "name": "Facility J — Summit Valley Medical Annex",
            "short_name": "Facility J",
            "type": "District Hospital",
            "region": "South-West Valley",
            "address": "830 Summit Crest Rd, Demo District (Synthetic)",
            "latitude": 42.3264,
            "longitude": -71.1588,
            "bed_capacity": 175,
            "cold_chain_capable": True,
            "contact_role": "Supply Operations Coordinator",
            "is_demo_data": True,
        },
    ]


def build_synthetic_medicines() -> List[Dict[str, Any]]:
    specs = [
        ("MED-X01", "Medicine X (Illustrative Essential Vial)", "DEMO-MX-001", "Emergency & Critical Care", "vials", "Ambient (15–25°C)", 9, 10, 18.0, "Essential"),
        ("MED-002", "Amoxicillin Clavulanate 875mg (Demo)", "DEMO-ABX-002", "Antibiotics", "packs", "Ambient (15–25°C)", 7, 12, 12.0, "Essential"),
        ("MED-003", "Ceftriaxone Injection 1g (Demo)", "DEMO-ABX-003", "Antibiotics", "vials", "Ambient (15–25°C)", 8, 10, 9.0, "Essential"),
        ("MED-004", "Epinephrine Auto-Dose Ampoule (Demo)", "DEMO-EMC-004", "Emergency & Critical Care", "ampoules", "Ambient (15–25°C)", 11, 14, 24.0, "Essential"),
        ("MED-005", "Insulin Glargine 100 IU/mL Pen (Demo)", "DEMO-END-005", "Endocrinology", "pens", "Cold Chain (2–8°C)", 10, 14, 32.0, "Essential"),
        ("MED-006", "Normal Saline 0.9% 1000mL Bag (Demo)", "DEMO-IVF-006", "IV Fluids & Electrolytes", "bags", "Ambient (15–25°C)", 5, 10, 4.0, "Essential"),
        ("MED-007", "Albuterol Nebulizer Solution (Demo)", "DEMO-RSP-007", "Respiratory", "vials", "Ambient (15–25°C)", 7, 12, 7.0, "High Priority"),
        ("MED-008", "Metoprolol Tartrate 50mg (Demo)", "DEMO-CV-008", "Cardiovascular", "packs", "Ambient (15–25°C)", 6, 10, 8.0, "High Priority"),
        ("MED-009", "Enoxaparin Sodium 40mg Syringe (Demo)", "DEMO-CV-009", "Cardiovascular", "syringes", "Ambient (15–25°C)", 9, 12, 19.0, "Essential"),
        ("MED-010", "Acetaminophen IV 1000mg Vial (Demo)", "DEMO-ANL-010", "Analgesics", "vials", "Ambient (15–25°C)", 6, 10, 11.0, "Standard"),
        ("MED-011", "Ringer Lactate 500mL Infusion (Demo)", "DEMO-IVF-011", "IV Fluids & Electrolytes", "bags", "Ambient (15–25°C)", 5, 10, 5.0, "Essential"),
        ("MED-012", "Azithromycin 500mg Tablet Pack (Demo)", "DEMO-ABX-012", "Antibiotics", "packs", "Ambient (15–25°C)", 7, 10, 10.0, "High Priority"),
        ("MED-013", "Heparin Sodium 5000 IU/mL (Demo)", "DEMO-CV-013", "Cardiovascular", "vials", "Ambient (15–25°C)", 8, 14, 16.0, "Essential"),
        ("MED-014", "Budesonide Inhalation Respules (Demo)", "DEMO-RSP-014", "Respiratory", "ampoules", "Ambient (15–25°C)", 8, 12, 14.0, "High Priority"),
        ("MED-015", "Tetanus Toxoid Multi-Dose Vial (Demo)", "DEMO-VAC-015", "Vaccines & Biologics", "vials", "Cold Chain (2–8°C)", 12, 15, 22.0, "Essential"),
        ("MED-016", "Norepinephrine Bitartrate 4mg (Demo)", "DEMO-EMC-016", "Emergency & Critical Care", "ampoules", "Ambient (15–25°C)", 10, 14, 28.0, "Essential"),
        ("MED-017", "Metformin HCl 500mg Blister (Demo)", "DEMO-END-017", "Endocrinology", "packs", "Ambient (15–25°C)", 5, 10, 6.0, "Standard"),
        ("MED-018", "Piperacillin Tazobactam 4.5g (Demo)", "DEMO-ABX-018", "Antibiotics", "vials", "Ambient (15–25°C)", 9, 12, 21.0, "Essential"),
        ("MED-019", "Furosemide 20mg/2mL Injection (Demo)", "DEMO-CV-019", "Cardiovascular", "ampoules", "Ambient (15–25°C)", 6, 10, 5.0, "High Priority"),
        ("MED-020", "Morphine Sulfate 10mg/mL (Demo)", "DEMO-ANL-020", "Analgesics", "ampoules", "Controlled", 12, 14, 15.0, "Essential"),
        ("MED-021", "Potassium Chloride 20mEq Conc. (Demo)", "DEMO-IVF-021", "IV Fluids & Electrolytes", "vials", "Ambient (15–25°C)", 7, 10, 6.0, "High Priority"),
        ("MED-022", "Pediatric Rota-Shield Oral Dose (Demo)", "DEMO-VAC-022", "Vaccines & Biologics", "doses", "Cold Chain (2–8°C)", 14, 15, 26.0, "High Priority"),
        ("MED-023", "Vancomycin HCl 1g Lyophilized (Demo)", "DEMO-ABX-023", "Antibiotics", "vials", "Ambient (15–25°C)", 9, 12, 17.0, "Essential"),
        ("MED-024", "Atropine Sulfate 0.6mg/mL (Demo)", "DEMO-EMC-024", "Emergency & Critical Care", "ampoules", "Ambient (15–25°C)", 8, 12, 12.0, "Essential"),
        ("MED-025", "Levothyroxine Sodium 50mcg (Demo)", "DEMO-END-025", "Endocrinology", "packs", "Ambient (15–25°C)", 6, 10, 9.0, "Standard"),
        ("MED-026", "Dextrose 5% in Water 500mL (Demo)", "DEMO-IVF-026", "IV Fluids & Electrolytes", "bags", "Ambient (15–25°C)", 5, 10, 4.0, "Standard"),
        ("MED-027", "Ipratropium Bromide Mist 250mcg (Demo)", "DEMO-RSP-027", "Respiratory", "vials", "Ambient (15–25°C)", 7, 10, 10.0, "Standard"),
        ("MED-028", "Ketorolac Tromethamine 30mg (Demo)", "DEMO-ANL-028", "Analgesics", "ampoules", "Ambient (15–25°C)", 6, 10, 8.0, "Standard"),
        ("MED-029", "Amiodarone HCl 150mg/3mL (Demo)", "DEMO-CV-029", "Cardiovascular", "ampoules", "Ambient (15–25°C)", 10, 14, 22.0, "Essential"),
        ("MED-030", "Seasonal Influenza Quad Vial (Demo)", "DEMO-VAC-030", "Vaccines & Biologics", "vials", "Cold Chain (2–8°C)", 11, 14, 19.0, "High Priority"),
    ]
    return [
        {
            "id": s[0],
            "name": s[1],
            "generic_code": s[2],
            "category": s[3],
            "unit": s[4],
            "storage_requirement": s[5],
            "default_lead_time_days": s[6],
            "safety_stock_days": s[7],
            "unit_reference_cost": s[8],
            "criticality": s[9],
            "is_demo_data": True,
        }
        for s in specs
    ]


def build_synthetic_suppliers() -> List[Dict[str, Any]]:
    regions = ["Northeast Corridor", "East Seaboard", "Metro Hub", "Coastal Logistics", "Inland Depot"]
    tiers = ["Primary", "Secondary", "Emergency"]
    suppliers: List[Dict[str, Any]] = [
        {
            "id": "SUP-1",
            "name": "MedCore Regional Distributors (Demo)",
            "region": "Northeast Corridor",
            "lead_time_days": 6,
            "reliability_score_pct": 96,
            "min_order_units": 40,
            "cold_chain_certified": True,
            "contract_tier": "Primary",
            "is_demo_data": True,
        },
        {
            "id": "SUP-2",
            "name": "Atlantic BioPharma Logistics (Demo)",
            "region": "East Seaboard",
            "lead_time_days": 9,
            "reliability_score_pct": 93,
            "min_order_units": 60,
            "cold_chain_certified": True,
            "contract_tier": "Secondary",
            "is_demo_data": True,
        },
        {
            "id": "SUP-3",
            "name": "RapidCare Emergency Depot (Demo)",
            "region": "Metro Hub",
            "lead_time_days": 3,
            "reliability_score_pct": 91,
            "min_order_units": 20,
            "cold_chain_certified": False,
            "contract_tier": "Emergency",
            "is_demo_data": True,
        },
    ]
    prefixes = [
        "NorthStar Pharma", "HarborMed Supply", "Beacon Clinical", "Meridian Health",
        "Crestline Bio", "CareLink Logistics", "Summit Formulary", "Clearwater Rx",
        "Vanguard ColdChain", "Seaport Medical", "Baystate Distributors", "Aegis Therapeutics",
        "Cascade Depot", "Horizon Biologics", "Pinnacle Infusion", "Keystone Generics",
        "Unity Medical Hub",
    ]
    for idx, pname in enumerate(prefixes, start=4):
        suppliers.append(
            {
                "id": f"SUP-{idx}",
                "name": f"{pname} (Demo)",
                "region": regions[idx % len(regions)],
                "lead_time_days": 4 + (idx % 9),
                "reliability_score_pct": 87 + (idx % 11),
                "min_order_units": 25 + (idx % 4) * 15,
                "cold_chain_certified": idx % 3 != 0,
                "contract_tier": tiers[idx % len(tiers)],
                "is_demo_data": True,
            }
        )
    return suppliers


def generate_synthetic_batches_and_consumption(
    facilities: List[Dict[str, Any]],
    medicines: List[Dict[str, Any]],
    seed: int = 20261206,
) -> tuple[List[Dict[str, Any]], Dict[str, np.ndarray]]:
    """
    Generates exactly 1,000 reproducible synthetic inventory batches and
    90,000 daily consumption records (90 days x 1,000 batches) using NumPy.
    Preserves the illustrative Medicine X scenario and edge cases.
    """
    rng = np.random.default_rng(seed)
    med_map = {m["id"]: m for m in medicines}

    # Featured scenario + deterministic edge-case batches (first 20 batches)
    anchor_specs = [
        # Illustrative Medicine X scenario: FAC-A=5 (2.5/day), FAC-B=100 (exp Dec 28), FAC-C=20, FAC-D=140
        ("BAT-1001", "MED-X01", "FAC-A", "MX-2026-A09", 5, 2.5, 25, 9, _iso_offset(133), _iso_offset(-87), "rising"),
        ("BAT-1002", "MED-X01", "FAC-B", "MX-2026-B14", 100, 1.8, 22, 9, _iso_offset(22), _iso_offset(-155), "steady"),
        ("BAT-1003", "MED-X01", "FAC-C", "MX-2026-C03", 20, 1.4, 16, 9, _iso_offset(98), _iso_offset(-55), "steady"),
        ("BAT-1004", "MED-X01", "FAC-D", "MX-2026-D21", 140, 2.0, 30, 7, _iso_offset(259), _iso_offset(-35), "steady"),
        # High-risk shortages & near-expiry scenarios
        ("BAT-1005", "MED-004", "FAC-G", "EPI-26-G11", 14, 3.6, 42, 11, _iso_offset(164), _iso_offset(-108), "rising"),
        ("BAT-1006", "MED-004", "FAC-D", "EPI-26-D08", 165, 2.2, 35, 8, _iso_offset(206), _iso_offset(-65), "steady"),
        ("BAT-1007", "MED-005", "FAC-F", "INS-26-F04", 12, 2.4, 28, 10, _iso_offset(71), _iso_offset(-83), "rising"),
        ("BAT-1008", "MED-005", "FAC-E", "INS-26-E19", 145, 2.8, 36, 10, _iso_offset(18), _iso_offset(-209), "steady"),
        ("BAT-1009", "MED-003", "FAC-A", "CEF-26-A22", 28, 4.5, 45, 8, _iso_offset(218), _iso_offset(-47), "rising"),
        ("BAT-1010", "MED-003", "FAC-B", "CEF-26-B07", 260, 4.2, 50, 8, _iso_offset(27), _iso_offset(-171), "steady"),
        ("BAT-1011", "MED-016", "FAC-E", "NOR-26-E02", 11, 2.2, 28, 10, _iso_offset(184), _iso_offset(-69), "rising"),
        ("BAT-1012", "MED-016", "FAC-G", "NOR-26-G19", 112, 1.9, 24, 10, _iso_offset(117), _iso_offset(-116), "steady"),
        ("BAT-1013", "MED-006", "FAC-C", "NS9-26-C11", 48, 14.0, 120, 5, _iso_offset(298), _iso_offset(-26), "rising"),
        ("BAT-1014", "MED-006", "FAC-D", "NS9-26-D44", 820, 16.0, 160, 5, _iso_offset(344), _iso_offset(-52), "steady"),
        ("BAT-1015", "MED-009", "FAC-I", "ENX-26-I08", 32, 3.1, 38, 9, _iso_offset(6), _iso_offset(-230), "steady"),
        ("BAT-1016", "MED-018", "FAC-J", "PIP-26-J15", 19, 3.4, 40, 9, _iso_offset(150), _iso_offset(-62), "rising"),
        ("BAT-1017", "MED-018", "FAC-B", "PIP-26-B30", 185, 3.0, 36, 9, _iso_offset(14), _iso_offset(-195), "steady"),
        # Expired quarantine lots
        ("BAT-1018", "MED-022", "FAC-H", "ROT-25-H01", 18, 0.8, 12, 14, _iso_offset(-8), _iso_offset(-370), "steady"),
        ("BAT-1019", "MED-015", "FAC-F", "TET-25-F09", 14, 0.6, 10, 12, _iso_offset(-17), _iso_offset(-382), "steady"),
        # Edge cases: Zero stock + Zero consumption
        ("BAT-1020", "MED-023", "FAC-I", "VAN-26-I00", 0, 2.5, 30, 9, _iso_offset(120), _iso_offset(-70), "steady"),
        ("BAT-1021", "MED-027", "FAC-H", "IPR-26-H00", 42, 0.0, 18, 7, _iso_offset(160), _iso_offset(-60), "zero"),
    ]

    batches: List[Dict[str, Any]] = []
    # Shape: (1000, 90) float array storing 90 days of daily consumption per batch
    consumption_matrix = np.zeros((1000, 90), dtype=np.float32)

    for idx, spec in enumerate(anchor_specs):
        (
            bid,
            mid,
            fac_id,
            bnum,
            qty,
            avg_daily,
            safety,
            lead,
            exp_date,
            rec_date,
            pattern,
        ) = spec
        mfg_date = (date.fromisoformat(rec_date) - timedelta(days=45)).isoformat()
        if pattern == "zero":
            series = np.zeros(90, dtype=np.float32)
        elif pattern == "rising":
            trend = np.linspace(0.75 * avg_daily, 1.22 * avg_daily, 90)
            noise = rng.normal(0.0, max(0.08, avg_daily * 0.08), 90)
            series = np.clip(trend + noise, 0.0, None).round(2).astype(np.float32)
        else:
            noise = rng.normal(0.0, max(0.05, avg_daily * 0.07), 90)
            series = np.clip(avg_daily + noise, 0.0, None).round(2).astype(np.float32)

        consumption_matrix[idx] = series
        batches.append(
            {
                "id": bid,
                "batch_number": bnum,
                "medicine_id": mid,
                "facility_id": fac_id,
                "available_quantity": qty,
                "unit": med_map[mid]["unit"],
                "manufacturing_date": mfg_date,
                "expiry_date": exp_date,
                "received_date": rec_date,
                "minimum_safety_stock": safety,
                "average_daily_consumption": avg_daily,
                "lead_time_days": lead,
                "last_updated": f"{DEMO_REFERENCE_DATE}T12:00:00Z",
                "recent_consumption_history": [float(round(x, 1)) for x in series[-14:]],
                "movements": [
                    {
                        "id": f"MOV-{idx + 1}-A",
                        "date": _iso_offset(-1),
                        "type": "Dispensed" if qty > 0 else "Adjusted",
                        "quantity_delta": -max(1, int(round(avg_daily))) if qty > 0 else 0,
                        "note": "Synthetic daily dispensing log",
                    },
                    {
                        "id": f"MOV-{idx + 1}-B",
                        "date": rec_date,
                        "type": "Received",
                        "quantity_delta": max(qty + 20, 40),
                        "note": "Initial synthetic shipment",
                    },
                ],
                "is_demo_data": True,
            }
        )

    # Generate remaining 979 batches to total 1,000 batches and 90,000 daily consumption points
    fac_ids = [f["id"] for f in facilities]
    med_ids = [m["id"] for m in medicines]

    for idx in range(len(anchor_specs), 1000):
        bid = f"BAT-{1001 + idx}"
        mid = med_ids[idx % len(med_ids)]
        fac_id = fac_ids[(idx * 3 + idx // len(med_ids)) % len(fac_ids)]
        med = med_map[mid]

        # Mix healthy, low, critical, surplus, near-expiry, and occasional zero-edge batches
        scenario_bucket = idx % 20
        base_daily = float(round(rng.uniform(1.0, 8.5), 1))
        safety = int(max(8, round(base_daily * med["safety_stock_days"])))
        lead = int(med["default_lead_time_days"])

        if scenario_bucket == 0:
            qty = int(rng.integers(1, max(3, int(base_daily * 4))))
            exp_offset = int(rng.integers(65, 240))
        elif scenario_bucket == 1:
            qty = int(rng.integers(int(safety * 2.5), int(safety * 5.0)))
            exp_offset = int(rng.integers(10, 35))
        elif scenario_bucket == 2:
            qty = int(rng.integers(10, 45))
            exp_offset = int(rng.integers(-20, -1))
        elif scenario_bucket == 19:
            qty = 0
            exp_offset = int(rng.integers(80, 220))
        else:
            qty = int(rng.integers(max(12, int(base_daily * 15)), max(30, int(base_daily * 45))))
            exp_offset = int(rng.integers(45, 360))

        rec_offset = -int(rng.integers(15, 180))
        rec_date = _iso_offset(rec_offset)
        mfg_date = _iso_offset(rec_offset - int(rng.integers(30, 90)))
        exp_date = _iso_offset(exp_offset)

        # 90-day consumption profile with subtle weekly seasonality
        days_idx = np.arange(90, dtype=np.float32)
        seasonal = 1.0 + 0.1 * np.sin(2.0 * np.pi * days_idx / 7.0)
        noise = rng.normal(0.0, max(0.05, base_daily * 0.1), 90)
        series = np.clip(base_daily * seasonal + noise, 0.0, None).round(2).astype(np.float32)
        consumption_matrix[idx] = series

        bnum = f"{mid.replace('MED-', '')}-{fac_id.replace('FAC-', '')}-{idx:03d}"
        batches.append(
            {
                "id": bid,
                "batch_number": bnum,
                "medicine_id": mid,
                "facility_id": fac_id,
                "available_quantity": qty,
                "unit": med["unit"],
                "manufacturing_date": mfg_date,
                "expiry_date": exp_date,
                "received_date": rec_date,
                "minimum_safety_stock": safety,
                "average_daily_consumption": base_daily,
                "lead_time_days": lead,
                "last_updated": f"{DEMO_REFERENCE_DATE}T08:00:00Z",
                "recent_consumption_history": [float(round(x, 1)) for x in series[-14:]],
                "movements": [
                    {
                        "id": f"MOV-{idx + 1}-A",
                        "date": rec_date,
                        "type": "Received",
                        "quantity_delta": max(qty, 20),
                        "note": "Seeded synthetic batch",
                    }
                ],
                "is_demo_data": True,
            }
        )

    consumption_by_batch = {
        batches[i]["id"]: consumption_matrix[i] for i in range(len(batches))
    }
    return batches, consumption_by_batch
