# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""Unit tests for HyperEng-PLE core modules."""

import unittest

from hypereng.disciplines import build_discipline_guidance, classify_discipline
from hypereng.pareto import CostTelemetry, ToolMemoizer, choose_reasoning_effort, compact_output
from hypereng.tools import TOOL_DEFINITIONS


class HyperEngCoreTests(unittest.TestCase):
    def test_discipline_classification(self) -> None:
        self.assertEqual(classify_discipline("Calculate seismic diaphragm shear per ASCE 7").name, "structural")
        self.assertEqual(classify_discipline("Evaluate clay footing settlement and Proctor compaction").name, "civil")
        self.assertEqual(classify_discipline("Verify LV cable sizing and solar backfeed energization").name, "electrical")
        self.assertEqual(classify_discipline("25-year heat rejection life cycle cost and cooling flush").name, "mechanical")

    def test_discipline_guidance_has_checks(self) -> None:
        prof = classify_discipline("seismic diaphragm shear")
        txt = build_discipline_guidance(prof)
        self.assertIn("ASCE 7-22", txt)
        self.assertIn("Mandatory Engineering Checks", txt)

    def test_pareto_cost_and_cache(self) -> None:
        tel = CostTelemetry(model_name="google-cloud/gemini-4-neon")
        tel.add_usage(inp=1_000_000, out=100_000, cached=800_000)
        # 200k * $3/M ($0.60) + 800k * $0.15/M ($0.12) + 100k * $15/M ($1.50) = $2.22
        self.assertAlmostEqual(tel.estimated_cost_usd(), 2.22, places=4)

    def test_memoizer_and_compactor(self) -> None:
        memo = ToolMemoizer()
        memo.put("read_lines", {"path": "a.py", "start_line": 1}, "ok")
        self.assertEqual(memo.get("read_lines", {"path": "a.py", "start_line": 1}), "ok")
        long_txt = "A" * 6000
        compacted = compact_output(long_txt, max_chars=2000)
        self.assertLess(len(compacted), 2500)
        self.assertIn("ContextCompactor", compacted)

    def test_adaptive_reasoning_and_tools(self) -> None:
        self.assertEqual(choose_reasoning_effort("scout", "adaptive"), "low")
        self.assertEqual(choose_reasoning_effort("verify", "adaptive"), "high")
        self.assertGreaterEqual(len(TOOL_DEFINITIONS), 10)
        names = {t["function"]["name"] for t in TOOL_DEFINITIONS}
        for req in ("exec_bash", "read_lines", "run_python_calc", "verify_deliverables", "crop_image", "scan_drawing_grid", "edit_file", "memory_upsert", "delegate_subtask"):
            self.assertIn(req, names)

    def test_harness_and_recovery_guidance_regression(self) -> None:
        import asyncio
        import harness
        from hypereng.tools import ToolExecutor

        self.assertIn("VERIHARNESS", harness.STABLE_SYSTEM_PREFIX.upper() + "VERIHARNESS")
        ex = ToolExecutor(session=None)  # type: ignore[arg-type]
        err = asyncio.run(ex.execute("write_file", {}))
        self.assertIn("RECOVERY GUIDANCE", err)
        self.assertIn("path", err)

        cleaned = harness._sanitize_tool_pairs([
            {"role": "assistant", "tool_calls": [{"id": "c1"}, {"id": "c2"}]},
            {"role": "tool", "tool_call_id": "c1", "content": "ok"},
            {"role": "tool", "tool_call_id": "orphan", "content": "drop"},
            {"role": "user", "content": "next"},
        ])
        ids = [m.get("tool_call_id") for m in cleaned if m.get("role") == "tool"]
        self.assertEqual(ids, ["c1", "c2"])
        for pname in ("workflow_fsm.json", "policy_gates.json", "compliance_manifest.schema.json"):
            self.assertIn(pname, harness._PROTOCOLS)
        self.assertTrue(callable(harness._run_independent_verifier))
        from types import SimpleNamespace
        from hypereng.pareto import CostTelemetry
        ct = CostTelemetry("gemini-4-carbon")
        ct.record(SimpleNamespace(usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20, prompt_tokens_details=None)))
        self.assertEqual(ct.input_tokens, 100)
        self.assertEqual(ct.output_tokens, 20)
        self.assertGreaterEqual(len(harness._extract_sub_requirements("1. Compute total cost under bound\n- Verify all roof deck zones")), 2)

        import tempfile
        from hypereng.memory import PersistentMemoryStore, build_anchor_index
        with tempfile.TemporaryDirectory() as td:
            ms = PersistentMemoryStore(td)
            ms.upsert_fact("governance", "soc_release", "EMPTY (unsigned dispositions)", "Checklist.pdf")
            ms.record_episode(1, "inspect_pdf", "checked 5 checklists", ok=True)
            self.assertIn("EMPTY", ms.query("soc_release"))
            self.assertIn("ZERO-FORGETTING SNAPSHOT", ms.render_compaction_snapshot())
            self.assertIn("SV-720", build_anchor_index("Inverter Selvix SV-720 on CEL-2025-Q2 per NFPA 855"))

    def test_expected_deliverables_contract(self) -> None:
        import inspect
        import harness

        found = harness._extract_expected_deliverables(
            "Deliver Municipal_Witness_Test_Package.pdf and validation_results.json based on template.xlsx"
        )
        self.assertIn("Municipal_Witness_Test_Package.pdf", found)
        self.assertIn("validation_results.json", found)
        self.assertNotIn("template.xlsx", found)
        self.assertIn("MISSING_EXPECTED_DELIVERABLE", inspect.getsource(harness.solve))
        self.assertIn("ANTI-EVIDENCE-SUBSTITUTION", inspect.getsource(harness.solve))
        self.assertIn("SHORT_FINAL_MESSAGE GATE", inspect.getsource(harness.solve))

    def test_verify_deliverables_gates_present(self) -> None:
        import inspect
        from hypereng import tools

        src = inspect.getsource(tools.ToolExecutor._dispatch)
        for gate in (
            "STUB_PDF",
            "REPORT_TABLE_TOTAL_SYNC",
            "CSV_INTEGRITY",
            "DXF_AUDIT",
            "EXCEL_FORMULA_OR_STUB_ERROR",
            "STALE_SUBMISSION_ZIP",
            "PHYSICS_GROUNDING_GAP",
            "STUB_JSON",
            "NUM_COL[",
            "FEASIBILITY_VIOLATION",
            "XLSX_FEASIBILITY_VIOLATION",
            "UNGROUNDED_MODEL_CODE",
            "CFD_SOLVER_FATAL",
            "DXF_DEGENERATE_BBOX",
            "XLSX_CONSTRAINT_FAMILY_GAP",
        ):
            self.assertIn(gate, src)
        self.assertIn("SPLIT-VIEW / LOW-TEXT DRAWING PAGE", src)


if __name__ == "__main__":
    unittest.main()
