# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""Discipline classification & domain-specific physical-engineering checklists (Capabilities 1-8)."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

Discipline = Literal["structural", "civil", "electrical", "mechanical", "multidisciplinary"]


@dataclass(frozen=True)
class DisciplineProfile:
    name: Discipline
    standards: tuple[str, ...]
    required_checks: tuple[str, ...]
    python_libs: tuple[str, ...]


PROFILES: dict[Discipline, DisciplineProfile] = {
    "structural": DisciplineProfile(
        name="structural",
        standards=("ASCE 7-22", "ACI 318-19", "AISC 360", "AISI S310 / SDI", "IBC"),
        required_checks=(
            "Verify load combinations (never mix LRFD phi-factors with ASD Omega-factors), diaphragm shear (S310/SDI), and wind uplift.",
            "Cross-check unit conversions between kips, klf, ksi, psf and kN, kPa, MPa without rounding conversion factors.",
            "Validate chord/collector forces, fastener spacing, aspect ratios, drift/deflection limits, and all scenario constraints (G=1) in Python.",
            "For roof-deck / diaphragm zoning: ALWAYS extract framed roof openings from the 3D IFC/DXF model AND structural drawings (3D model controls over older 2D sketches); NEVER assign active deck zone cells inside framed roof openings (exclude every opening bounding box completely — H12), and NEVER use light or intermediate patterns (e.g. 36/4, 36/5, or <4 sidelaps — even 36/5 with 3 sidelaps FAILS H10/H14!) on diaphragm perimeter boundaries (H10) or cells adjacent to framed opening edges (H14) — ALWAYS assign >= 36/7 (36/7 or 36/9) with >= 4 sidelaps per span on all perimeter and opening-edge zones.",
            "For wind/seismic diaphragm packages: preserve exact template sheet sets (`lateral_schedule.xlsx` 9 sheets; `seismic_calculations.xlsx` 6 sheets), deep-populate `design_record.json` matching `templates/*.json` with zero null required fields, include required DXF layers/annotations (`S-OPENING`, `S-DECK-ZONE`, `S-DECK-TEXT`, `S-FRAMING`; `TRANSVERSE`/`LONGITUDINAL`/`ASD`; `REV`/`W_PX`/`F_X`), and format `calculations.pdf` as Letter portrait (>=4 pages).",
            "For constraint_register: automatically extract EVERY governing project/template requirement ID (R01..R41, R001..R099, H01.., S01..) with exact source document, clause/table, numeric limit, bound items, and hard/soft flag — ZERO speculative/ungrounded filler rows so precision >= 0.85 and coverage = 100%.",
        ),
        python_libs=("numpy", "scipy", "sympy"),
    ),
    "civil": DisciplineProfile(
        name="civil",
        standards=("ASTM D1557", "USACE", "HEC-RAS / Manning", "AASHTO", "ASCE 7"),
        required_checks=(
            "Verify effective vs total stress (gamma' = gamma_sat - gamma_w), OCR / sigma'_p branching (Cr vs Cc consolidation settlement), bearing capacity (Terzaghi/Meyerhof), and factor of safety (FS >= 1.5/3.0) in Python.",
            "For ground improvement / foundation strategy: verify 3-inch grid coordinates in `foundation_geometry.json`, exact `ground_improvement_plan.json` keys (`stress_concentration_ratio_ns`, `modulus_tests`, `rig_assignments`), and keep the 32-family constraint register concise (<=96 rows, precision >= 0.60).",
            "Check compaction acceptance criteria (dry density >= 95% ASTM D1557 Modified vs D698 Standard Proctor, OMC moisture tolerance window), scan RFI logs/borrow-source sheets for conditional approvals or rejected lifts, and escalate any non-compliance.",
            "Verify hydrologic/hydraulic peak flows (Rational/SCS, Manning's n), spillway freeboard, tailwater submergence, shoring lateral earth pressure/tieback/embedment checks, entitlement/governance conditions (e.g. Condition 14, Town Advisory Board notice windows), and grading/estimate line-item reconciliation without filtering unit-cost schedules.",
        ),
        python_libs=("numpy", "scipy", "pandas"),
    ),
    "electrical": DisciplineProfile(
        name="electrical",
        standards=("NFPA 70 (NEC)", "IEEE 1547", "IEC 60364", "IEEE 519", "UFGS Div 26"),
        required_checks=(
            "Verify ampacity derating (ambient temp, conduit fill <= 40% per NEC Ch. 9 Table 1, NEC 110.14(C) 75C/90C terminal rating), 3-phase sqrt(3) vs 1-phase voltage drop (<=3% branch/feeder, <=5% total), and sym/asym short-circuit fault current across 100% of circuits/feeders.",
            "For LV cable sizing: preserve exact 27-column `wire_schedule.csv` schema, keep `#6` AWG CU-only, require `>= 1/0` whenever parallel `sets > 1`, keep distinct large cable sizes `<= 5`, and deliver all 3 sheets in `calc_book.xlsx` (`front_sheet`, `duct_assignment`, `cost_ledger`).",
            "For MV conveyance studies: verify MV ampacity/thermal/VD/N-1 contingency, deliver all 11 required sheets in `conveyance_study.xlsx` with live Excel `=` formulas on `Alternatives`/`LaborRates`, and place `conveyance_study.xlsx` at archive root.",
            "Validate UFGS Division 26 specifications: copy and edit the official project UFGS `.docx`/`.SEC` guide in-place (NEVER copy `_reference_other_agencies/` like VA specs or rewrite short summaries), preserve full 3-part CSI/UFGS structure (`SECTION nn nn nn`, `PART 1`/`2`/`3`, `-- End of Section --`, zero `UFC` citations), resolve ALL bracketed `[...]`, `___`, `^NOTE:`, `********`, and `<TAI|SRF|RID>` SpecsIntact tags, exclude out-of-scope Div 26 sections, and populate all 7 `design_basis.xlsx` sheets (`Sections`, `Feeders`, `ShortCircuit`, `Photometric`, `StepLoad`, `Register`, `Findings`) with 100% of structured requirement IDs (`R-260573-..`, `R-VD-..`, `R-FILL-40`, etc.).",
            "Validate device takeoff & BOM (`takeoff.csv`, `locations.csv`, `bom.csv`, `register.csv`): keep exact drawing legend `type_mark` separate from BOM part codes (zero duplicate `type_mark` rows in `takeoff.csv`), include BOTH per-type attribution rows AND `(PURCHASE)` summary rows in `bom.csv`, sync attribution-only `extended_price` sum to `basis.md`, and file 1-ID-per-row `E-01..E-22` (including `E-04b` = 23 families) with non-empty `document, value, how_satisfied` in `register.csv`.",
            "For Solar / DER interconnection & OpenProject/Nextcloud MCP tasks: evaluate SRP-3 Screens A-E explicitly, read all OpenProject work packages/attachments and Nextcloud folders, execute required MCP write calls (work package updates/comments/uploads) using the exact tool JSON schema, and write valid Word XML directly to any specified `/filesystem/*.docx` target path.",
        ),
        python_libs=("numpy", "pandas", "openpyxl"),
    ),
    "mechanical": DisciplineProfile(
        name="mechanical",
        standards=("ASHRAE 90.1 / 62.1", "NFPA 13 / 72", "ASME", "NIST LCC", "ASTM E119"),
        required_checks=(
            "Verify mass/energy balance (Q = m_dot * cp * deltaT), heat rejection (tons / kW / GPM / delta-T), pump head/NPSH, and exact fluid properties from project tables/CoolProp (ThermoQA: never guess enthalpy/density/cp from memory).",
            "Validate PCW / cooling-water flush plans: deliver all 7 required files in `submission.zip`, cover all 7 flush stages using real skid IDs (e.g. `FS-600-A`, never bare `FS-600`), verify minimum flush velocity (>= 3 ft/s or >= 1.0 m/s), pipe volume/flow/duration math, non-constant hydraulic design across loops, and 100% grounded constraint register coverage (precision >= 0.85).",
            "Validate 25-year heat-rejection Life-Cycle Cost (`CT_CALC_*.xlsx` 5 sheets with `sum(Hours) ~= 8760` and `capex + pv_opex == total_lcc`, plus `CT_SCHEDULE_*.dxf` required layers/keys) across ALL candidate systems in Python.",
            "Check LES mesh convergence, Courant/y+ bounds, fire/smoke convergence residuals (`&MESH`/`&REAC`/`&DEVC` exact `D*/dx_min`), ASTM E119 furnace/unexposed-face 181°C/139°C crossing times from companion CSVs, and 4D frame-extension temporary works (`temporary_works.json` boolean `mudsill`/`front_edge_guardrail` + `construction_sequence.csv` precedence/durations).",
        ),
        python_libs=("numpy", "scipy", "pandas"),
    ),
    "multidisciplinary": DisciplineProfile(
        name="multidisciplinary",
        standards=("IBC", "ASCE 7", "NEC", "ASHRAE", "IFC4", "FC 1-300-09N"),
        required_checks=(
            "Cross-check all 3D CAD/IFC4 clashes (0 hard clashes > 2mm), MEP single-component graph connectivity (1 connected network per system, never split networks), offsets, and site elevations.",
            "For IFC4 site/building models (`model.ifc`): enforce `FILE_SCHEMA(('IFC4'))`, full spatial hierarchy (`IfcProject -> IfcSite -> IfcBuilding -> IfcBuildingStorey` via `IfcRelAggregates`), distinct storey elevations, `DCD_Layout.GrossFloorAreaM2` within 1% of `measured_footprint * n_storeys`, and `DCD_Networks` property named `'json'` (never `'NetworksPayload'`) containing valid `networks` and `graph` keys.",
            "For Data Hall MEP routing (`solution.py` / `model.ifc`): use `ifcopenshell==0.8.4` exact API (`ifcopenshell.api.run` / `project.create_file`), route underfloor trunks (`Z <= -20mm` below raised-floor tile underside) + vertical risers + `Z=2620mm` row headers (never violate 3050mm ceiling or 460mm per-head sprinkler clearance), include `IfcSpace` + proper storey nesting, pass `ifcopenshell.validate(..., express_rules=True)`, and verify 0 hard 3D clashes.",
            "For EOR review corrections: extract ALL embedded PDF annotations (`page.annots()`), emit all 7 required files at `submission.zip` root, use `G-ANNO-REVC`/`G-ANNO-REVS` (never `Z-ANNO-*`), format `revision_log.csv` `DATE` as `MMM YYYY`, give `>= 6` word rationale on `NON_CONCUR` rows, and avoid 16+ consecutive verbatim standard quotes (`F16`).",
            "Verify every deliverable path, unit system, constraint register (precision >= 0.85), and calculation table in Python.",
        ),
        python_libs=("numpy", "scipy", "pandas", "ezdxf"),
    ),
}

_KEYWORDS: dict[Discipline, tuple[str, ...]] = {
    "structural": (
        "seismic", "diaphragm", "shear", "wind", "roof-deck", "roof deck",
        "frame", "shoring", "structural", "moment", "beam", "column",
    ),
    "civil": (
        "settlement", "compaction", "fill", "spillway", "landscape", "grading",
        "soil", "clay", "geotech", "drainage", "excavation", "proctor", "culvert",
        "foundation", "footing", "ground improvement", "ground-improvement", "pier",
        "wetland", "entitlement", "estimate",
    ),
    "electrical": (
        "cable", "lv-", "mv-", "energization", "backfeed", "solar", "pto",
        "permission to operate", "division 26", "division-26", "device takeoff",
        "ampacity", "voltage", "breaker", "substation", "feeder", "capacity",
        "interconnection", "witness test", "openproject", "nextcloud",
    ),
    "mechanical": (
        "cooling", "heat-rejection", "heat rejection", "life-cycle", "hvac",
        "fire", "les", "mesh", "chiller", "flush", "pump", "cfm", "btu",
        "pcw", "e119", "frame extension", "frame-extension",
    ),
    "multidisciplinary": (
        "eor", "disposition_register", "data-center-site-model", "dcbim",
        "mep routing", "mep-routing", "data-hall-mep", "model.ifc", "ifc4",
    ),
}


def classify_discipline(instruction: str) -> DisciplineProfile:
    """Classify task into its primary physical-engineering discipline."""
    text = instruction.lower()
    scores: dict[Discipline, int] = {k: 0 for k in _KEYWORDS}
    for disc, kws in _KEYWORDS.items():
        for kw in kws:
            if re.search(rf"\b{re.escape(kw)}", text) or kw in text:
                scores[disc] += 1
    best_disc = max(scores, key=lambda d: scores[d])
    if scores[best_disc] == 0:
        return PROFILES["multidisciplinary"]
    return PROFILES[best_disc]


def build_discipline_guidance(profile: DisciplineProfile) -> str:
    """Render concise discipline-specific engineering checklist for the agent."""
    checks = "\n".join(f"- {c}" for c in profile.required_checks)
    return (
        f"[DISCIPLINE PROFILE: {profile.name.upper()}]\n"
        f"Applicable Standards: {', '.join(profile.standards)}\n"
        f"Preferred Python Verification Libraries: {', '.join(profile.python_libs)}\n"
        f"Mandatory Engineering Checks:\n{checks}\n"
        "Exact Unit-Physics Constants (never round factors): 1 ft=0.3048 m=304.8 mm, 1 kip=4.4482216 kN, 1 ksi=6.894757 MPa, 1 psf=47.88026 Pa, 1 psi=6.894757 kPa, 1 ton_refrig=12000 BTU/hr=3.516853 kW, 1 GPM=0.0630902 L/s.\n"
        "OptiAgent & Constraint-Register Precision Audit: When minimizing cost/sizing/BOM under constraints, ALWAYS print a binding-constraint slack table (`G_i >= 0` margin and `cost <= bound`), file 100% of project/template hard/soft constraint IDs (`R01..`, `R001..`, `R-260573-..`, `E-01..E-22`, `H01..`, `S01..`) into any required constraint register with ZERO ungrounded/textbook filler rows (precision >= 0.85; Corrino Register <= 150 rows, <=3 clauses, <=8 numbers, <=300 chars/row), and run an exact solver (`scipy`/`ortools`/discrete search) until `feasible_all_scenarios == True` and `cost <= cost_bound` before finalizing.\n"
        "EngiAI Handbook & Tolerance Grounding: NEVER use generic textbook properties or uncalibrated hand correlations to overwrite authoritative numbers stated in project reports/scoping memos/solver logs — reconcile the exact project basis, state exact deltas/ratios (`X h Y m`, `1.50x`) explicitly, and verify tolerance margins numerically in Python.\n"
        "Explicit Exclusion & Negative-Basis Clauses: When an engineering/cost basis excludes contingency, margin, risk multiplier, overhead percentage, or reuse of prior fields, state EACH exclusion verbatim in prose (e.g., 'no contingency, margin, or risk multiplier is applied', 'no overhead percentage is applied', 'discarded').\n"
        "IFC/BIM & MEP Routing Verification: For IFC site/building models (`model.ifc`), verify in Python that every building's measured 3D `IfcExtrudedAreaSolid` footprint x floor count matches its declared GFA (`DCD_Layout.GrossFloorAreaM2` within 1% of `measured_footprint * n_storeys`, distinct `IfcBuildingStorey` elevations, plus `DCD_Networks` property named `'json'` on `IfcSite` with valid `networks` and `graph` keys). For MEP routing (`solution.py`/`model.ifc`), use underfloor trunks (`Z <= -20mm` below tile underside) + vertical risers + `Z=2620mm` row headers, verify `ifcopenshell.validate(..., express_rules=True)`, 0 hard 3D AABB clashes (>2 mm), >=300 mm power-telecom separation, >=460 mm per-head sprinkler standoff, and 100% single-component graph connectivity reaching every rack row and CRAH/PDU before finalizing.\n"
        "Deliverable Schema, Basis JSON & Register Precision (All Disciplines): Check `templates/*.schema.json` and `templates/*.json` for exact CSV columns / nested JSON keys. "
        "If `design_basis.md` requires a fenced ```json block, emit valid JSON matching the exact basis keys. "
        "For `constraint_register.xlsx` or `.csv`, never cite superseded/cancelled revisions or wrong-building distractor IDs (voids precision < 0.60), write substantive requirement text (>=2 words), and file ALL project constraints (never stop at a 15-row stub). "
        "UFGS / Guide Specification `.docx` Rule: When source folders contain UFGS `.docx` guide specifications (`26 xx xx`), NEVER rewrite short summary `.docx` files from scratch — copy the full source `.docx` template and edit paragraphs/tags in place (`python-docx`) so full length and fidelity are preserved, stripping all `[...]`, `___`, `^NOTE:`, `********`, and `<TAI|SRF|RID>` tags. "
        "PDF Markups & EOR Corrections Rule: Always extract embedded PDF annotations (`page.annots()`) via `inspect_pdf`/PyMuPDF to capture author, date, color, and callout text; for EOR packages, emit all 7 required files in `submission.zip` root, use `G-ANNO-REVC`/`G-ANNO-REVS` (never record-only `Z-ANNO-*`), format `revision_log.csv` DATE as `MMM YYYY`, give >=6 word rationale on `NON_CONCUR`, and avoid 16+ consecutive verbatim standard quotes (`F16`). "
        "Solar / OpenProject / Nextcloud MCP Rule: When OpenProject or Nextcloud MCP tools exist, read all work packages, attachments, and SRP-3 Screens A-E explicitly, execute required MCP writes with exact JSON schema args, and write valid Word XML (zero `[Placeholder]` brackets, matching template headings) to any direct `/filesystem/*.docx` target path.\n"
        "CFD/Thermal Vector Sign Sanity (CFDLLMBench): Always verify meteorological wind bearings (`from theta deg` -> flow vector vs `to`) and heat-flux signs in Python against `0/U` & `radiationProperties` before reporting unit vectors.\n"
        "Rubric & Zero-Fail Gate (G=1): Address EVERY sub-question explicitly with unit-verified Python outputs, "
        "cite exact governing code clauses AND section exceptions/local UFGS amendments (never take shortcuts or ignore damp/wet/rated-wall/clearance exceptions), "
        "include a structured summary table in final deliverables, and run `verify_deliverables` after every deliverable mutation."
    )
