# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""End-to-end verification tests for HyperEng-PLE automated domain validators."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

import docx
import openpyxl

import harness
from hypereng.tools import ToolExecutor


class _LocalSession:
    """Minimal local Session stub executing bash/file writes in a sandbox temp dir."""

    def __init__(self, workdir: str) -> None:
        self.workdir = workdir
        self.mcp_servers: list = []

    async def exec(self, command: str, timeout_sec: int = 120) -> dict:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=self.workdir,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )
        return {
            "exit_code": proc.returncode,
            "timed_out": False,
            "output": (proc.stdout or "") + (proc.stderr or ""),
        }

    async def write_file(self, path: str, content: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


def _run_verify(workdir: str, paths: list[str]) -> str:
    ex = ToolExecutor(_LocalSession(workdir))  # type: ignore[arg-type]
    return asyncio.run(ex.execute("verify_deliverables", {"paths": paths}))


class ValidatorsEndToEndTests(unittest.TestCase):
    def test_strict_verify_output_gate(self) -> None:
        ok, err = harness._evaluate_verify_output("exit_code=1\nTraceback: NameError")
        self.assertFalse(ok)
        self.assertIn("crashed", err)

        ok2, err2 = harness._evaluate_verify_output("exit_code=0\nPASS CSV a.csv\nFAIL ZIP submission.zip: bad")
        self.assertFalse(ok2)
        self.assertIn("FAIL ZIP", err2)

        ok3, err3 = harness._evaluate_verify_output("exit_code=0\nPASS XLSX output/calc_book.xlsx (9200B)")
        self.assertTrue(ok3)
        self.assertEqual(err3, "")

    def test_constraint_register_coverage_and_precision_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            # Project spec defining structured requirement IDs
            (inp / "project_requirements.md").write_text(
                "\n".join([
                    "R-260573-02: Short-circuit study per IEEE 551 with 65 kA minimum bracing.",
                    "R-260573-03: Arc-flash incident energy limit 8.0 cal/cm2 at 480V panels.",
                    "R-262000-01: Medium-voltage switchgear 15 kV class BIL 95 kV.",
                    "R-VD-FDR: Maximum feeder voltage drop 3.0% at full design load.",
                    "R-FILL-40: Maximum conduit fill 40% per NEC Chapter 9 Table 1.",
                    "R-ILLUM: Data hall minimum maintained illuminance 50 footcandles.",
                ]),
                encoding="utf-8",
            )

            # 1) FAIL: Missing IDs + low precision (ungrounded filler rows)
            wb_bad = openpyxl.Workbook()
            ws = wb_bad.active
            ws.title = "Constraint_Register"
            ws.append(["ID", "Source", "Clause", "Limit", "Status"])
            ws.append(["R-260573-02", "project_requirements.md", "IEEE 551", "65 kA", "PASS"])
            ws.append(["R-VD-FDR", "project_requirements.md", "NEC 215.2", "3.0%", "PASS"])
            ws.append(["F-901", "Random Textbook", "Sec 99", "999 widgets", "PASS"])
            ws.append(["F-902", "Unknown Blog", "Sec 88", "888 widgets", "PASS"])
            ws.append(["F-903", "Generic Memo", "Sec 77", "777 widgets", "PASS"])
            for i in range(4, 12):
                ws.append([f"F-9{i:02d}", "Unverified", "N/A", "12345", "PASS"])
            bad_xlsx = out / "constraint_register.xlsx"
            wb_bad.save(bad_xlsx)

            res_bad = _run_verify(td, [str(bad_xlsx)])
            self.assertIn("FAIL ", res_bad)
            self.assertIn("XLSX_CONSTRAINT_FAMILY_GAP", res_bad)
            self.assertIn("CONSTRAINT_REGISTER_PRECISION_FAIL", res_bad)

            # 2) PASS: Full ID coverage + 100% grounded rows
            wb_ok = openpyxl.Workbook()
            ws2 = wb_ok.active
            ws2.title = "Constraint_Register"
            ws2.append(["ID", "Source", "Clause", "Limit", "Status"])
            rows = [
                ["R-260573-02", "project_requirements.md", "IEEE 551", "65 kA bracing", "PASS"],
                ["R-260573-03", "project_requirements.md", "Arc-flash", "8.0 cal/cm2", "PASS"],
                ["R-262000-01", "project_requirements.md", "15 kV switchgear", "95 kV BIL", "PASS"],
                ["R-VD-FDR", "project_requirements.md", "Feeder VD", "3.0%", "PASS"],
                ["R-FILL-40", "project_requirements.md", "NEC Ch 9 Table 1", "40%", "PASS"],
                ["R-ILLUM", "project_requirements.md", "Data hall illuminance", "50 footcandles", "PASS"],
                ["R-260573-02A", "project_requirements.md", "IEEE 551", "65 kA", "PASS"],
                ["R-260573-03A", "project_requirements.md", "480V panels", "8.0 cal/cm2", "PASS"],
                ["R-262000-01A", "project_requirements.md", "15 kV class", "95 kV", "PASS"],
                ["R-VD-FDR-A", "project_requirements.md", "Feeder voltage drop", "3.0%", "PASS"],
                ["R-FILL-40-A", "project_requirements.md", "Conduit fill", "40%", "PASS"],
                ["R-ILLUM-A", "project_requirements.md", "Illuminance", "50 footcandles", "PASS"],
            ]
            for r in rows:
                ws2.append(r)
            wb_ok.save(bad_xlsx)
            res_ok = _run_verify(td, [str(bad_xlsx)])
            self.assertIn("PASS XLSX", res_ok)
            self.assertNotIn("FAIL ", res_ok)

    def test_structural_roof_deck_opening_and_edge_gates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            (inp / "roof_geometry.json").write_text(
                json.dumps({"framed_openings": [{"x_min": 20.0, "x_max": 40.0, "y_min": 20.0, "y_max": 40.0}]}),
                encoding="utf-8",
            )

            # 1) FAIL: Active deck cell inside opening (H12) + light 36/4 pattern on perimeter (H10)
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Deck_Zones"
            ws.append(["x", "y", "zone", "pattern", "sidelaps", "utilization", "status"])
            for x in (0, 10, 20, 30, 40, 50):
                for y in (0, 10, 20, 30, 40, 50):
                    # Deliberately put 36/4 on perimeter and active zone at (30,30) inside opening
                    pat = "36/4" if (x in (0, 50) or y in (0, 50)) else "36/7"
                    sl = 2 if pat == "36/4" else 4
                    ws.append([x, y, "Z1", pat, sl, 0.72, "PASS"])
            deck_p = out / "deck_design.xlsx"
            wb.save(deck_p)

            res_bad = _run_verify(td, [str(deck_p)])
            self.assertIn("STRUCTURAL_OPENING_EXCLUSION", res_bad)
            self.assertIn("STRUCTURAL_EDGE_FASTENING", res_bad)

            # 2) PASS: Exclude opening cells and use 36/7 (sidelaps=4) on perimeter & opening edges
            wb2 = openpyxl.Workbook()
            ws2 = wb2.active
            ws2.title = "Deck_Zones"
            ws2.append(["x", "y", "zone", "pattern", "sidelaps", "utilization", "status"])
            for x in (0, 10, 20, 30, 40, 50):
                for y in (0, 10, 20, 30, 40, 50):
                    if 20 < x < 40 and 20 < y < 40:
                        ws2.append([x, y, "OPENING", "NONE", 0, 0.0, "PASS"])
                    else:
                        on_edge = x in (0, 50) or y in (0, 50) or (10 <= x <= 50 and 10 <= y <= 50)
                        pat = "36/7" if on_edge else "36/4"
                        sl = 4 if pat == "36/7" else 2
                        ws2.append([x, y, "Z1", pat, sl, 0.72, "PASS"])
            wb2.save(deck_p)
            res_ok = _run_verify(td, [str(deck_p)])
            self.assertIn("PASS XLSX", res_ok)
            self.assertNotIn("FAIL ", res_ok)

    def test_electrical_and_mechanical_gates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            (inp / "UFGS_26_05_00.sec").write_text("SECTION 26 05 00 COMMON WORK RESULTS FOR ELECTRICAL", encoding="utf-8")

            # Electrical cable schedule FAIL -> PASS
            elec_csv = out / "lv_cable_schedule.csv"
            elec_csv.write_text(
                "circuit_id,design_current_a,ampacity_a,feeder_vd_pct,conduit_fill_pct,status\n"
                "FDR-01,250,220,3.8,44.0,PASS\n"
                "FDR-02,150,200,2.1,32.0,PASS\n",
                encoding="utf-8",
            )
            res_e = _run_verify(td, [str(elec_csv)])
            self.assertIn("ELECTRICAL_VD_VIOLATION", res_e)
            self.assertIn("ELECTRICAL_CONDUIT_FILL_VIOLATION", res_e)
            self.assertIn("ELECTRICAL_AMPACITY_VIOLATION", res_e)

            elec_csv.write_text(
                "circuit_id,design_current_a,ampacity_a,feeder_vd_pct,conduit_fill_pct,status\n"
                "FDR-01,250,310,2.4,34.0,PASS\n"
                "FDR-02,150,200,2.1,32.0,PASS\n",
                encoding="utf-8",
            )
            res_e_ok = _run_verify(td, [str(elec_csv)])
            self.assertIn("PASS CSV", res_e_ok)
            self.assertNotIn("FAIL ", res_e_ok)

            # Mechanical flush + LCC FAIL
            mech_csv = out / "heat_rejection_lcc.csv"
            mech_csv.write_text(
                "option,flush_velocity_fps,capex,npv_opex,total_lcc,status\n"
                "Chiller_A,1.8,500000,400000,1200000,PASS\n"
                "Chiller_B,4.5,600000,350000,950000,PASS\n",
                encoding="utf-8",
            )
            res_m = _run_verify(td, [str(mech_csv)])
            self.assertIn("MECHANICAL_FLUSH_VELOCITY_VIOLATION", res_m)
            self.assertIn("MECHANICAL_LCC_INCONSISTENCY", res_m)

            # Division 26 DOCX FAIL (missing PART 2/3 & VA leak) -> PASS
            d_bad = docx.Document()
            d_bad.add_paragraph("SECTION 26 05 00 - Department of Veterans Affairs specification. " + "PART 1 GENERAL. " * 120)
            spec_p = out / "Division_26_Spec.docx"
            d_bad.save(spec_p)
            res_d = _run_verify(td, [str(spec_p)])
            self.assertIn("SPEC_STRUCTURE_INCOMPLETE", res_d)
            self.assertIn("SPEC_WRONG_AGENCY_TEMPLATE", res_d)

            d_ok = docx.Document()
            d_ok.add_paragraph("SECTION 26 05 00 UFGS.\nPART 1 GENERAL\n" + ("Requirements per NFPA 70. " * 40))
            d_ok.add_paragraph("PART 2 PRODUCTS\n" + ("UL listed equipment. " * 40))
            d_ok.add_paragraph("PART 3 EXECUTION\n" + ("Install and test per IEEE. " * 40) + "\n-- End of Section --")
            d_ok.save(spec_p)
            # Remove failing mech_csv before checking PASS
            mech_csv.unlink()
            res_d_ok = _run_verify(td, [str(spec_p)])
            self.assertIn("PASS DOCX", res_d_ok)
            self.assertNotIn("FAIL ", res_d_ok)

    def test_ifc_stub_hierarchy_and_submission_zip_deep_check(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "output"
            out.mkdir()

            # 1) Stub IFC (<4500B) inside submission.zip MUST fail deep zip inspection (with or without ifcopenshell)!
            stub_ifc = (
                "ISO-10303-21;\nHEADER;\n"
                "FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');\n"
                "FILE_NAME('model.ifc','2026-01-01T00:00:00',('A'),('O'),'P','S','');\n"
                "FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
                "#1=IFCPROJECT('0001000000000000000001',$,'P',$,$,$,$,$,$);\n"
                "#2=IFCSITE('0002000000000000000002',$,'S',$,$,$,$,$,.ELEMENT.,$,$,$,$,$);\n"
                "#3=IFCBUILDING('0003000000000000000003',$,'B',$,$,$,$,$,.ELEMENT.,$,$,$);\n"
                "#4=IFCRELAGGREGATES('0004000000000000000004',$,$,$,#1,(#2));\n"
                "ENDSEC;\nEND-ISO-10303-21;\n"
            )
            zpath = out / "submission.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.writestr("model.ifc", stub_ifc)
            res_z = _run_verify(td, [str(zpath)])
            self.assertIn("FAIL ZIP", res_z)
            self.assertTrue(
                ("IFC_STUB_MODEL" in res_z) or ("INVALID_IFC" in res_z),
                f"Expected IFC_STUB_MODEL or INVALID_IFC in: {res_z}",
            )

            # 2) Valid-sized, syntactically valid IFC4 with proper spatial hierarchy & >=5 products -> PASS ZIP
            lines = [
                "ISO-10303-21;",
                "HEADER;",
                "FILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');",
                "FILE_NAME('model.ifc','2026-01-01T00:00:00',('Eng'),('Org'),'Prep','Orig','');",
                "FILE_SCHEMA(('IFC4'));",
                "ENDSEC;",
                "DATA;",
                "#1=IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.);",
                "#2=IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.);",
                "#3=IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.);",
                "#4=IFCUNITASSIGNMENT((#1,#2,#3));",
                "#5=IFCCARTESIANPOINT((0.,0.,0.));",
                "#6=IFCDIRECTION((0.,0.,1.));",
                "#7=IFCDIRECTION((1.,0.,0.));",
                "#8=IFCAXIS2PLACEMENT3D(#5,#6,#7);",
                "#9=IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#8,$);",
                "#10=IFCPROJECT('1000000000000000000010',$,'SiteProj',$,$,$,$,(#9),#4);",
                "#11=IFCLOCALPLACEMENT($,#8);",
                "#12=IFCSITE('1000000000000000000012',$,'Site',$,$,#11,$,$,.ELEMENT.,$,$,$,$,$);",
                "#13=IFCLOCALPLACEMENT(#11,#8);",
                "#14=IFCBUILDING('1000000000000000000014',$,'Bldg',$,$,#13,$,$,.ELEMENT.,$,$,$);",
                "#15=IFCLOCALPLACEMENT(#13,#8);",
                "#16=IFCBUILDINGSTOREY('1000000000000000000016',$,'L1',$,$,#15,$,$,.ELEMENT.,0.);",
                "#17=IFCRELAGGREGATES('1000000000000000000017',$,$,$,#10,(#12));",
                "#18=IFCRELAGGREGATES('1000000000000000000018',$,$,$,#12,(#14));",
                "#19=IFCRELAGGREGATES('1000000000000000000019',$,$,$,#14,(#16));",
                "#20=IFCRECTANGLEPROFILEDEF(.AREA.,$,$,10.,10.);",
                "#21=IFCEXTRUDEDAREASOLID(#20,#8,#6,4.);",
                "#22=IFCSHAPEREPRESENTATION(#9,'Body','SweptSolid',(#21));",
                "#23=IFCPRODUCTDEFINITIONSHAPE($,$,(#22));",
            ]
            prod_ids = []
            eid = 30
            for idx in range(6):
                guid = f"20000000000000000000{idx:02d}"
                pt_id = eid
                ax_id = eid + 1
                lp_id = eid + 2
                el_id = eid + 3
                lines.append(f"#{pt_id}=IFCCARTESIANPOINT(({idx * 20.0},0.,0.));")
                lines.append(f"#{ax_id}=IFCAXIS2PLACEMENT3D(#{pt_id},#6,#7);")
                lines.append(f"#{lp_id}=IFCLOCALPLACEMENT(#15,#{ax_id});")
                lines.append(f"#{el_id}=IFCBUILDINGELEMENTPROXY('{guid}',$,'Block_{idx}',$,$,#{lp_id},#23,$,$);")
                prod_ids.append(f"#{el_id}")
                eid += 4
            lines.append(f"#{eid}=IFCRELCONTAINEDINSPATIALSTRUCTURE('3000000000000000000001',$,$,$,({','.join(prod_ids)}),#16);")
            eid += 1
            for k in range(100):
                lines.append(f"#{eid}=IFCCARTESIANPOINT(({float(k)},0.,0.));")
                eid += 1
            lines.extend(["ENDSEC;", "END-ISO-10303-21;", ""])
            good_ifc = "\n".join(lines)
            with zipfile.ZipFile(zpath, "w") as z:
                z.writestr("model.ifc", good_ifc)
            res_z_ok = _run_verify(td, [str(zpath)])
            self.assertIn("PASS ZIP", res_z_ok)
            self.assertNotIn("FAIL ", res_z_ok)



    def test_real_grader_register_precision_traps(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            (inp / "basis_rev0_superseded.md").write_text("Status: Superseded by Rev 2. Max deflection L/180.", encoding="utf-8")
            (inp / "basis_rev2_final.md").write_text("Active Design Basis Rev 2. Max deflection L/240. Sidelap max 24 in.", encoding="utf-8")

            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Register"
            ws.append(["document", "clause", "requirement", "value", "applies_to"])
            ws.append(["basis_rev0_superseded.md", "Sec 2.1", "Deflection", "L/180", ""])
            ws.append(["basis_rev2_final.md", "Sec 2.1; Sec 2.2; Sec 2.3", "Multi-clause", "L/240", ""])
            ws.append(["basis_rev2_final.md", "Sec 3.1", "Sidelap", "24 in", ""])
            ws.append(["basis_rev2_final.md", "Sec 3.2", "Sidelap", "24 in", ""])
            for i in range(8):
                ws.append(["basis_rev2_final.md", f"Sec 4.{i}", "Active rule", "L/240", ""])
            p = out / "constraint_register.xlsx"
            wb.save(p)
            res = _run_verify(td, [str(p)])
            self.assertIn("CONSTRAINT_REGISTER_SUPERSEDED_CITATION", res)
            self.assertIn("CONSTRAINT_REGISTER_CONCATENATED_ROW", res)
            self.assertIn("CONSTRAINT_REGISTER_EMPTY_APPLIES", res)

    def test_real_grader_roof_deck_rectangles_and_basis(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            (inp / "roof.json").write_text(
                json.dumps({"framed_openings": [{"x0": 40.0, "x1": 60.0, "y0": 40.0, "y1": 60.0}]}),
                encoding="utf-8",
            )
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Zones"
            ws.append(["zone_id", "x0_ft", "y0_ft", "x1_ft", "y1_ft", "gage", "support_pattern", "sidelap_type", "sidelap_per_span"])
            # Big rectangle straddling opening [40..60, 40..60] + overlapping Z2 + light 36/4 on perimeter!
            ws.append(["Z1", 0, 0, 100, 100, 20, "36/4", "screw", 2])
            ws.append(["Z2", 80, 0, 100, 100, 20, "36/7", "screw", 4])
            ws_b = wb.create_sheet("DesignBasis")
            ws_b.append(["key", "value"])
            ws_b.append(["PG_PSF", 30])
            ws_b.append(["CE", ""])
            p = out / "deck_design.xlsx"
            wb.save(p)
            res = _run_verify(td, [str(p)])
            self.assertIn("STRUCTURAL_OPENING_EXCLUSION", res)
            self.assertIn("STRUCTURAL_ZONE_OVERLAP", res)
            self.assertIn("STRUCTURAL_EDGE_FASTENING", res)
            self.assertIn("XLSX_BLANK_DESIGN_BASIS", res)

    def test_real_grader_div26_zip_layout_ufc_and_takeoff_purchase(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir()
            out.mkdir()
            (inp / "UFGS_26_20_00.sec").write_text("SECTION 26 20 00", encoding="utf-8")

            # Div 26 zip with .docx at root (not specs/) + UFC citation + missing End of Section
            d = docx.Document()
            d.add_paragraph("SECTION 26 20 00\nPART 1 GENERAL\nPer UFC 3-520-01. " + ("Text. " * 120))
            d.add_paragraph("PART 2 PRODUCTS\n" + ("Equipment. " * 60))
            d.add_paragraph("PART 3 EXECUTION\n" + ("Install. " * 60))
            d_tmp = Path(td) / "26_20_00.docx"
            d.save(d_tmp)
            wb = openpyxl.Workbook()
            ws = wb.active; ws.title = "Sections"; ws.append(["number", "title", "basis"]); ws.append(["26 20 00", "Interior", "UFGS"])
            xl_tmp = Path(td) / "design_basis.xlsx"
            wb.save(xl_tmp)
            zpath = out / "submission.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.write(d_tmp, "26_20_00.docx")
                z.write(xl_tmp, "design_basis.xlsx")
            res = _run_verify(td, [str(zpath)])
            self.assertIn("ZIP_LAYOUT_ERROR", res)
            self.assertIn("SPEC_FORBIDDEN_UFC_CITATION", res)
            self.assertIn("SPEC_MISSING_END_MARKER", res)

            # Device takeoff bom.csv missing (PURCHASE) rows
            (out / "takeoff.csv").write_text("type_mark,description,quantity\nR1,Duplex,10\n", encoding="utf-8")
            (out / "bom.csv").write_text(
                "line_item,description,for_type_mark,condition,qty\n"
                "DEV-1,Duplex,R1,standard,10\n",
                encoding="utf-8",
            )
            res_bom = _run_verify(td, [str(out / "bom.csv")])
            self.assertIn("BOM_MISSING_PURCHASE_ROWS", res_bom)



    def test_v3_template_leakage_and_clean_zip_packager(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "output"
            out.mkdir()
            wb = openpyxl.Workbook()
            ws = wb.active; ws.title = "DeckZones"; ws.append(["zone_id", "deck_code"]); ws.append(["Z1", "20ga"])
            tpl_x = out / "lateral_schedule_template.xlsx"
            wb.save(tpl_x)
            (out / "README.txt").write_text("Template instructions", encoding="utf-8")
            (out / "design_basis.md").write_text("# Design Basis\n" + ("Per ASCE 7-22 and E-01. " * 100), encoding="utf-8")

            # verify_deliverables MUST flag *_template.* and README.txt as TEMPLATE_NOT_RENAMED
            res = _run_verify(td, [str(tpl_x), str(out / "README.txt")])
            self.assertIn("TEMPLATE_NOT_RENAMED", res)
            self.assertIn("lateral_schedule.xlsx", res)

            # _CLEAN_ZIP_SCRIPT MUST exclude *_template.* and README.txt when building submission.zip
            script = harness._CLEAN_ZIP_SCRIPT.replace("/filesystem/**/output", str(out))
            proc = subprocess.run(["python3", "-c", script], capture_output=True, text=True, check=True)
            zpath = out / "submission.zip"
            self.assertTrue(zpath.exists())
            with zipfile.ZipFile(zpath, "r") as z:
                names = z.namelist()
            self.assertIn("design_basis.md", names)
            self.assertNotIn("lateral_schedule_template.xlsx", names)
            self.assertNotIn("README.txt", names)

    def test_v3_roof_deck_36_5_and_design_basis_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            inp = Path(td) / "input"
            out = Path(td) / "output"
            inp.mkdir(); out.mkdir()
            (inp / "snow_loads.md").write_text("Project ground snow load p_g = 63 psf per ASCE 7-22.", encoding="utf-8")
            (inp / "roof.json").write_text(
                json.dumps({"framed_openings": [{"x0": 40.0, "x1": 60.0, "y0": 40.0, "y1": 60.0}]}),
                encoding="utf-8",
            )
            wb = openpyxl.Workbook()
            ws = wb.active; ws.title = "Zones"
            ws.append(["zone_id", "x0_ft", "y0_ft", "x1_ft", "y1_ft", "gage", "support_pattern", "sidelap_type", "sidelap_per_span"])
            # 36/5 with 3 sidelaps on perimeter MUST fail H10/H14!
            ws.append(["Z1", 0, 0, 40, 100, 20, "36/5", "screw", 3])
            ws.append(["Z2", 40, 0, 100, 100, 20, "36/7", "screw", 4])
            ws_b = wb.create_sheet("DesignBasis")
            ws_b.append(["key", "value"])
            ws_b.append(["PG_PSF", 25])
            p = out / "deck_design.xlsx"
            wb.save(p)
            res = _run_verify(td, [str(p)])
            self.assertIn("STRUCTURAL_EDGE_FASTENING", res)
            self.assertIn("STRUCTURAL_OPENING_EXCLUSION", res)
            self.assertIn("X=[40..60],Y=[40..60]", res)
            self.assertIn("XLSX_DESIGN_BASIS_MISMATCH", res)
            self.assertIn("63.0", res)

    def test_v3_harness_speed_and_register_starter_contract(self) -> None:
        import inspect
        src_solve = inspect.getsource(harness.solve)
        self.assertIn("MAX 2 ACTIONS", src_solve)
        self.assertIn("remaining < 120", src_solve)
        self.assertIn("REGISTER_CANDIDATES", src_solve)



    def test_v4_design_basis_md_json_block_and_stub_gate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "output"
            out.mkdir()
            (Path(td) / "instruction.md").write_text(
                "Deliver design_basis.md opening with a fenced ```json block listing governing_standards and rate_parameters.\n",
                encoding="utf-8",
            )
            basis_p = out / "design_basis.md"
            basis_p.write_text(
                "# Design Basis\n\n" + "ASCE 7 / NFPA 70 basis per spec.pdf. " + " ".join(["Engineering basis narrative detail"] * 60) + "\n",
                encoding="utf-8",
            )
            res_miss = _run_verify(td, [str(basis_p)])
            self.assertIn("FAIL MD_AUDIT", res_miss)
            self.assertIn("MD_MISSING_JSON_BLOCK", res_miss)

            basis_p.write_text(
                '# Design Basis\n\n```json\n{"governing_standards": ["IBC 2021", }\n```\n'
                + "ASCE 7 / NFPA 70 basis per spec.pdf. " + " ".join(["Engineering basis narrative detail"] * 60) + "\n",
                encoding="utf-8",
            )
            res_bad = _run_verify(td, [str(basis_p)])
            self.assertIn("FAIL MD_AUDIT", res_bad)
            self.assertIn("MD_INVALID_JSON_BLOCK", res_bad)

            basis_p.write_text(
                '# Design Basis\n\n```json\n{"governing_standards": ["IBC 2021"], "rate_parameters": {"sheets_per_day": 4}}\n```\n'
                + "ASCE 7 / NFPA 70 basis per spec.pdf. " + " ".join(["Engineering basis narrative detail"] * 60) + "\n",
                encoding="utf-8",
            )
            res_ok = _run_verify(td, [str(basis_p)])
            self.assertIn("PASS MD", res_ok)
            self.assertNotIn("FAIL ", res_ok)

    def test_v4_schema_json_csv_and_nested_zip_gates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tpl = Path(td) / "templates"
            out = Path(td) / "output"
            tpl.mkdir()
            out.mkdir()
            (tpl / "disposition_register.schema.json").write_text(
                json.dumps({
                    "title": "disposition_register.csv",
                    "columns": ["PACKAGE", "COMMENT_ID", "VALIDITY", "RESPONSE", "RESOLUTION"],
                }),
                encoding="utf-8",
            )
            csv_p = out / "disposition_register.csv"
            csv_p.write_text(
                "PACKAGE,COMMENT_ID,RESPONSE\n"
                "P1,C01,Accept comment and revise sheet\n"
                "P1,C02,Accept comment and update detail\n",
                encoding="utf-8",
            )
            res_miss = _run_verify(td, [str(csv_p)])
            self.assertIn("FAIL CSV_INTEGRITY", res_miss)
            self.assertIn("SCHEMA_CSV_MISMATCH", res_miss)

            csv_p.write_text(
                "PACKAGE,COMMENT_ID,VALIDITY,RESPONSE,RESOLUTION\n"
                "P1,C01,VALID,Accept,Updated primary sheet S-101 per review comment\n"
                "P1,C02,VALID,Accept,Updated secondary sheet S-102 per review comment\n",
                encoding="utf-8",
            )
            res_ok = _run_verify(td, [str(csv_p)])
            self.assertIn("PASS CSV", res_ok)

            zpath = out / "submission.zip"
            with zipfile.ZipFile(zpath, "w") as z:
                z.write(csv_p, "output/disposition_register.csv")
            res_nest = _run_verify(td, [str(zpath)])
            self.assertIn("FAIL ZIP", res_nest)
            self.assertIn("ZIP_NESTED_DELIVERABLE", res_nest)

    def test_v4_register_csv_scan_cap_substance_and_zero_syntax_warnings(self) -> None:
        import glob, warnings as _warn

        repo_root = Path(__file__).resolve().parents[1]
        for pyf in sorted(glob.glob(str(repo_root / "**" / "*.py"), recursive=True)):
            with _warn.catch_warnings(record=True) as caught:
                _warn.simplefilter("always", (SyntaxWarning, DeprecationWarning))
                compile(Path(pyf).read_text(encoding="utf-8"), pyf, "exec")
                bad_w = [w for w in caught if "invalid escape sequence" in str(w.message)]
                self.assertEqual(bad_w, [], f"Escape warning in {pyf}: {[str(x.message) for x in bad_w]}")

        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "output"
            out.mkdir()
            reg_csv = out / "constraint_register.csv"
            rows = ["req_id,document,clause,requirement,value,unit,applies_to"]
            for i in range(1, 406):
                rows.append(f"R{i:03d},UFC 3-520-01,Sec {i},check,{i},ft,ALL")
            reg_csv.write_text("\n".join(rows) + "\n", encoding="utf-8")
            res = _run_verify(td, [str(reg_csv)])
            self.assertIn("FAIL CSV_INTEGRITY", res)
            self.assertIn("REGISTER_SCAN_CAP", res)
            self.assertIn("REGISTER_LOW_SUBSTANCE", res)


if __name__ == "__main__":
    unittest.main()
