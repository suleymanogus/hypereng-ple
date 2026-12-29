# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""V5 Offline Mock-LLM Replay & 28-Task Deterministic Validator Verification Suite (Zero External API Keys)."""

from __future__ import annotations

import asyncio
import json
import os
import struct
import subprocess
import tempfile
import unittest
import zipfile
import zlib
from types import SimpleNamespace

import harness
from hypereng.disciplines import classify_discipline
from hypereng.pareto import CostTelemetry
from hypereng.tools import ToolExecutor


class LocalSubprocessSession:
    """Minimal local session mirroring taskbridge.TaskSession for offline tests."""

    def __init__(self, workdir: str, mcp_servers=None):
        self.workdir = workdir
        self.mcp_servers = mcp_servers or []

    async def exec(self, command: str, timeout_sec: int = 60):
        proc = subprocess.run(
            ["bash", "-lc", command],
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

    async def write_file(self, path: str, content: str):
        p = path if os.path.isabs(path) else os.path.join(self.workdir, path)
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(content)


def _make_minimal_valid_docx(path: str, body_text: str) -> None:
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        safe = body_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        z.writestr(
            "word/document.xml",
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{safe}</w:t></w:r></w:p></w:body></w:document>",
        )


def _make_minimal_xlsx(path: str, sheet_names: list[str], rows_by_sheet: dict[str, list[list]] | None = None, with_formula: bool = False) -> None:
    import openpyxl

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for sn in sheet_names:
        ws = wb.create_sheet(sn)
        rows = (rows_by_sheet or {}).get(sn) or [["ColA", "ColB"], ["v1", 10], ["v2", 20]]
        for r in rows:
            ws.append(r)
        if with_formula and sn == sheet_names[0]:
            ws["C2"] = "=B2*2"
    wb.save(path)


def _make_tiny_png(path: str, w: int = 20, h: int = 20) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + bytes([100, 150, 200] * w) for _ in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class V5All28TasksTests(unittest.TestCase):
    def _run_verify(self, workdir: str, paths: list[str]) -> str:
        ex = ToolExecutor(LocalSubprocessSession(workdir))
        return asyncio.run(ex.execute("verify_deliverables", {"paths": paths}))

    def test_v5_mock_llm_independent_verifier_and_harness_contracts(self):
        """Verify _run_independent_verifier no longer raises TypeError on tools= and actually returns defects/PASS."""
        captured_kwargs = []

        class MockCompletions:
            def __init__(self, reply_text: str):
                self._reply = reply_text

            async def create(self, **kwargs):
                captured_kwargs.append(kwargs)
                msg = SimpleNamespace(content=self._reply, tool_calls=None)
                usage = SimpleNamespace(prompt_tokens=100, completion_tokens=20, prompt_tokens_details=None)
                return SimpleNamespace(choices=[SimpleNamespace(message=msg)], usage=usage)

        mock_client = SimpleNamespace(chat=SimpleNamespace(completions=MockCompletions("ISSUES:\n1. Missing sign-off")))
        with tempfile.TemporaryDirectory() as td:
            ex = ToolExecutor(LocalSubprocessSession(td))
            tel = CostTelemetry("mock-model")
            res = asyncio.run(
                harness._run_independent_verifier(
                    mock_client, "mock-model", ex, "Write /filesystem/Memo.docx", "Done", tel
                )
            )
            self.assertIn("ISSUES:", res)
            self.assertEqual(len(captured_kwargs), 1)
            self.assertIn("tools", captured_kwargs[0])

        # Direct target path extraction & discipline routing checks
        self.assertIn(
            "/filesystem/Memo_Final.docx",
            harness._extract_direct_target_paths("Deliver the memo to /filesystem/Memo_Final.docx"),
        )
        self.assertIn(
            "Correspondence/Client/Memo_to_Callaway_2026-10-31.docx",
            harness._extract_direct_target_paths("Save to Correspondence/Client/Memo_to_Callaway_2026-10-31.docx"),
        )
        self.assertEqual(classify_discipline("foundation-strategy ground improvement pier settlement").name, "civil")
        self.assertEqual(classify_discipline("eor-review-corrections disposition_register.csv").name, "multidisciplinary")
        self.assertEqual(classify_discipline("data-center-site-model DCBim model.ifc").name, "multidisciplinary")
        self.assertEqual(classify_discipline("solar-supplemental-review OpenProject Nextcloud SRP-3").name, "electrical")

    def test_v5_mcp_schema_recovery_binary_redirect_and_png_crop(self):
        """Verify FastMCP nested schema hint, read_lines binary redirect, and stdlib PNG crop fallback."""
        with tempfile.TemporaryDirectory() as td:
            ex = ToolExecutor(LocalSubprocessSession(td))
            # 1. read_lines binary redirect
            r_bin = asyncio.run(ex.execute("read_lines", {"path": os.path.join(td, "calc.xlsx")}))
            self.assertIn("BINARY_FILE_REDIRECT", r_bin)
            self.assertIn("inspect_spreadsheet", r_bin)

            # 2. call_mcp_tool FastMCP validation error schema recovery
            class FakeMCPClient:
                async def call_tool(self, name, args):
                    return {"content": [{"type": "text", "text": "1 validation error for create_work_package: request.subject Field required"}]}

            ex.mcp_clients["openproject"] = FakeMCPClient()
            ex.mcp_schemas[("openproject", "create_work_package")] = ["request"]
            ex.mcp_full_schemas[("openproject", "create_work_package")] = {
                "required": ["request"],
                "properties": {"request": {"$ref": "#/$defs/WPReq"}},
                "$defs": {"WPReq": {"required": ["project_id", "subject"]}},
            }
            r_mcp = asyncio.run(
                ex.execute("call_mcp_tool", {"server_name": "openproject", "tool_name": "create_work_package", "arguments": {"request": {}}})
            )
            self.assertIn("MCP ERROR", r_mcp)
            self.assertIn("EXPECTED TOOL SCHEMA", r_mcp)
            self.assertIn("project_id", r_mcp)

            # 3. crop_image pure-stdlib PNG fallback (works even without PIL)
            png_p = os.path.join(td, "sheet.png")
            _make_tiny_png(png_p, 24, 24)
            r_crop = asyncio.run(ex.execute("crop_image", {"path": png_p, "x0": 0.1, "y0": 0.1, "x1": 0.8, "y1": 0.8}))
            self.assertIn("__IMAGE_DATA_URL__:image/png:", r_crop)

    def test_v5_group1_structural_nested_json_dxf_pdf_sheets(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "templates"), exist_ok=True)
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            with open(os.path.join(td, "templates", "design_record.json"), "w") as f:
                json.dump({"project": {"code": "ASCE 7-22", "wind_speed": 115}, "zones": []}, f)
            bad_j = os.path.join(td, "output", "design_record.json")
            with open(bad_j, "w") as f:
                json.dump({"project": {"code": "ASCE 7-22", "wind_speed": None}, "zones": [1]}, f)
            out_j = self._run_verify(td, [bad_j])
            self.assertIn("JSON_TEMPLATE_NULL_VALUE", out_j)

            bad_lat = os.path.join(td, "output", "lateral_schedule.xlsx")
            _make_minimal_xlsx(bad_lat, ["Summary", "Zones"])
            out_lat = self._run_verify(td, [bad_lat])
            self.assertIn("WIND_LATERAL_SCHEDULE_SHEETS", out_lat)

            bad_seis = os.path.join(td, "output", "seismic_calculations.xlsx")
            _make_minimal_xlsx(bad_seis, ["Summary", "Seismic"])
            out_seis = self._run_verify(td, [bad_seis])
            self.assertIn("SEISMIC_CALC_SHEETS", out_seis)

    def test_v5_group2_electrical_lv_mv_div26_takeoff(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            # LV wire_schedule.csv (<27 cols, #6 AL, parallel <1/0)
            ws_p = os.path.join(td, "output", "wire_schedule.csv")
            with open(ws_p, "w") as f:
                f.write("circuit,conductor_size,conductor_material,sets\nF1,#6,AL,1\nF2,#4,CU,2\n")
            out_ws = self._run_verify(td, [ws_p])
            self.assertIn("LV_WIRE_SCHEDULE_COLS", out_ws)
            self.assertIn("LV_WIRE_6AWG_ALUMINUM", out_ws)
            self.assertIn("LV_PARALLEL_UNDERSIZED", out_ws)

            # MV conveyance_study.xlsx (<11 sheets, no formulas)
            mv_p = os.path.join(td, "output", "conveyance_study.xlsx")
            _make_minimal_xlsx(mv_p, ["Summary", "Alternatives"], with_formula=False)
            out_mv = self._run_verify(td, [mv_p])
            self.assertIn("MV_MISSING_SHEETS", out_mv)
            self.assertIn("MV_MISSING_LIVE_FORMULAS", out_mv)

            # takeoff.csv duplicate type_mark + register.csv multi E-ID row
            tk_p = os.path.join(td, "output", "takeoff.csv")
            with open(tk_p, "w") as f:
                f.write("type_mark,count\nR1,10\nR1,5\n")
            out_tk = self._run_verify(td, [tk_p])
            self.assertIn("TAKEOFF_DUPLICATE_TYPE_MARK", out_tk)

            reg_p = os.path.join(td, "output", "register.csv")
            with open(reg_p, "w") as f:
                f.write("req_id,document,value,how_satisfied\n")
                for i in range(1, 6):
                    f.write(f"E-0{i} E-0{i+1},E-001,20A,Verified on drawings\n")
            out_reg = self._run_verify(td, [reg_p])
            self.assertIn("REGISTER_MULTI_E_ID_ROW", out_reg)

    def test_v5_group3_mechanical_pcw_ct_lcc_4d(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            # PCW bare FS-600 inside submission.zip
            z_p = os.path.join(td, "output", "submission.zip")
            with zipfile.ZipFile(z_p, "w") as z:
                z.writestr("flush_plan.md", "# PCW Flush Plan\nStage 1 uses skid FS-600 for main header.\n" + "Detail " * 400 + " per ASME B31.3.")
            out_pcw = self._run_verify(td, [z_p])
            self.assertIn("PCW_BARE_SKID_ID", out_pcw)

            # CT_CALC_*.xlsx hours sum != 8760 & <5 sheets
            ct_p = os.path.join(td, "output", "CT_CALC_Test.xlsx")
            _make_minimal_xlsx(
                ct_p,
                ["Summary", "Weather"],
                {"Weather": [["Bin", "Hours"], ["B1", 1000], ["B2", 1000], ["B3", 1000], ["B4", 1000]]},
            )
            out_ct = self._run_verify(td, [ct_p])
            self.assertIn("CT_CALC_MISSING_SHEETS", out_ct)
            self.assertIn("CT_HOURS_SUM_ERROR", out_ct)

            # 4D temporary_works.json non-bool + construction_sequence.csv invalid predecessor
            tw_p = os.path.join(td, "output", "temporary_works.json")
            with open(tw_p, "w") as f:
                json.dump({"mudsill": "yes", "front_edge_guardrail": True}, f)
            out_tw = self._run_verify(td, [tw_p])
            self.assertIn("TWP_BOOLEAN_REQUIRED", out_tw)

            sq_p = os.path.join(td, "output", "construction_sequence.csv")
            with open(sq_p, "w") as f:
                f.write("activity_id,duration_days,predecessors\nA1,5,None\nA2,-2,A99\n")
            out_sq = self._run_verify(td, [sq_p])
            self.assertIn("SEQ_NONPOSITIVE_DURATION", out_sq)
            self.assertIn("SEQ_PREDECESSOR_INVALID", out_sq)

    def test_v5_group5_geotech_foundation_and_corrino_register(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            fg_p = os.path.join(td, "output", "foundation_geometry.json")
            with open(fg_p, "w") as f:
                json.dump({"piers": [{"id": "P1", "x_ft": 10.13, "y_ft": 20.0}]}, f)
            out_fg = self._run_verify(td, [fg_p])
            self.assertIn("FOUNDATION_GRID_ERROR", out_fg)

            gi_p = os.path.join(td, "output", "ground_improvement_plan.json")
            with open(gi_p, "w") as f:
                json.dump({"modulus_tests": [1, 2]}, f)
            out_gi = self._run_verify(td, [gi_p])
            self.assertIn("GROUND_IMPROVEMENT_MISSING_KEYS", out_gi)

    def test_v5_group6_direct_docx_ooxml_and_placeholders(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            # Malformed OOXML (missing [Content_Types].xml)
            bad_dx = os.path.join(td, "output", "BadMemo.docx")
            with zipfile.ZipFile(bad_dx, "w") as z:
                z.writestr("word/document.xml", "<w:document/>")
            out_bad = self._run_verify(td, [bad_dx])
            self.assertIn("DOCX_MALFORMED_OOXML", out_bad)

            # Valid OOXML but unresolved [PE Number] placeholder
            ph_dx = os.path.join(td, "output", "GoodMemo.docx")
            _make_minimal_valid_docx(ph_dx, ("Engineering review memo signed by [PE Number]. " * 40))
            out_ph = self._run_verify(td, [ph_dx])
            self.assertIn("PLACEHOLDER_DOCX", out_ph)

    def test_v5_group7_eor_date_and_nonconcur_rationale(self):
        with tempfile.TemporaryDirectory() as td:
            os.makedirs(os.path.join(td, "output"), exist_ok=True)
            rl_p = os.path.join(td, "output", "revision_log.csv")
            with open(rl_p, "w") as f:
                f.write("SHEET,REV,DATE,DESCRIPTION\nS-101,1,2026-10-15,Updated beam\n")
            out_rl = self._run_verify(td, [rl_p])
            self.assertIn("EOR_DATE_FORMAT_ERROR", out_rl)

            dr_p = os.path.join(td, "output", "disposition_register.csv")
            with open(dr_p, "w") as f:
                f.write("COMMENT_ID,DISPOSITION,RESOLUTION\nC1,NON_CONCUR,No change.\n")
            out_dr = self._run_verify(td, [dr_p])
            self.assertIn("EOR_NON_CONCUR_SHORT_RATIONALE", out_dr)

    def test_v5_real_28_tasks_templates_and_instructions_replay(self):
        """Replay all 28 real PLE task instructions from ple-tests-lite offline (zero external API keys)."""
        tasks_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ple-tests-lite", "tasks"))
        if not os.path.isdir(tasks_root):
            self.skipTest("ple-tests-lite/tasks not present in local checkout")
        task_dirs = sorted(d for d in os.listdir(tasks_root) if os.path.isdir(os.path.join(tasks_root, d)))
        self.assertEqual(len(task_dirs), 28, f"Expected 28 PLE tasks, found {len(task_dirs)}")
        for tname in task_dirs:
            inst_p = os.path.join(tasks_root, tname, "instruction.md")
            self.assertTrue(os.path.isfile(inst_p), f"Missing instruction.md for {tname}")
            inst = open(inst_p, "r", encoding="utf-8", errors="replace").read()
            prof = classify_discipline(tname + "\n" + inst)
            self.assertIn(prof.name, ("structural", "civil", "electrical", "mechanical", "multidisciplinary"))
            # Ensure deliverable extraction never crashes on any of the 28 real instructions
            _ = harness._extract_expected_deliverables(inst)
            _ = harness._extract_direct_target_paths(inst)


if __name__ == "__main__":
    unittest.main()
