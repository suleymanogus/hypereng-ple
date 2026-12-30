# HyperEng-PLE — Discipline-Routed, Pareto-Cached Physical-Engineering Agent Harness

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Model](https://img.shields.io/badge/Model-google--cloud%2Fgemini--4--neon-4285F4?logo=google)](submission.yaml)
[![PLE Kit](https://img.shields.io/badge/ple--kit-ready_to_submit-10B981)](submission.yaml)
[![Artifacts](https://img.shields.io/badge/Dev_Artifacts-29%2F29_Usable-06B6D4)](artifacts/)

**HyperEng-PLE (V5)** is an open-source (`Apache-2.0`) autonomous physical-engineering agent harness built for **Google – Agent Harness on Physical-Engineering's Last Exam (PLE)**. It pairs `google-cloud/gemini-4-neon` (`REASONING_EFFORT=high`, `MAX_OUTPUT_TOKENS=32000`) with a deterministic 4-discipline router, prompt-cache-aligned Pareto execution, protocol-enforced finite-state gates, and domain-specific verification tools across structural, geotechnical, electrical, and mechanical engineering workflows.

---

## System Architecture

```mermaid
flowchart TD
    A[Task Instruction + Workspace] --> B[4-Discipline Router<br/>hypereng/disciplines.py]
    B --> C[Stable Prompt-Cache Prefix<br/>hypereng/pareto.py]
    C --> D[Workflow FSM<br/>Scout → Plan → Compute → Verify → Repair]
    D --> E[Tool & Computation Layer<br/>hypereng/tools.py]
    E --> F[Python / SciPy / SymPy / Pandas]
    E --> G[PDF / XLSX / DXF / IFC4 Parsers]
    E --> H[Local MCP Bridge<br/>taskbridge.py]
    D --> I[Deterministic Policy & Compliance Gates<br/>hypereng/protocols/]
    I -->|Pass / Repair Loop| D
    I -->|2-Pass Verified| J[Final Engineering Deliverables]
```

---

## Core Engineering Components

| Module / File | Responsibility | Key Capabilities |
| :--- | :--- | :--- |
| [`harness.py`](harness.py) | Orchestration loop & deadline guard | Multi-phase `Scout → Plan → Compute → Independent Verify → Repair` loop with `Session.time_left()` budget control, `HYPERENG_VERIFY_PASSES=2`, and `HYPERENG_MAX_TURNS=105`. |
| [`hypereng/disciplines.py`](hypereng/disciplines.py) | Domain classification & code guards | `classify_discipline()` & `build_discipline_guidance()` covering **Structural** (`ASCE 7`, `ACI 318`, `AISC 360`), **Civil/Geotechnical** (`ASTM D1557`, `USCS`), **Electrical/Power/Solar** (`NFPA 70`, `NEC`), and **Mechanical/HVAC/Fire** (`ASHRAE 90.1`, `NFPA 13`). |
| [`hypereng/tools.py`](hypereng/tools.py) | Deterministic engineering tools & verifiers | Enforced Python computation (`numpy`, `scipy`, `sympy`, `pandas`), surgical line-range file inspection, PDF specification indexing (`pypdf`), Excel formula auditing (`openpyxl`), CAD/DXF inspection (`ezdxf`), IFC4 hierarchy & clash verification, and UFGS/Division-26 specification checks. |
| [`hypereng/pareto.py`](hypereng/pareto.py) | Prompt-cache & token efficiency | `choose_reasoning_effort()` (`adaptive` phase scaling), `compact_output()` (`3600`-char bounded compaction), and read-only tool memoization under a cache-aligned system prefix (`HYPERENG_CACHE_PREFIX=1`). |
| [`hypereng/memory.py`](hypereng/memory.py) | Structured context anchoring | `build_anchor_index()` preserves critical equations, units, file paths, and constraint IDs across long multi-turn runs. |
| [`hypereng/protocols/`](hypereng/protocols/) | Formal execution contracts | `workflow_fsm.json` (phase transitions), `policy_gates.json` (deterministic pre-submission gates), and `compliance_manifest.schema.json` (structured verification manifest). |
| [`taskbridge.py`](taskbridge.py) & [`serve.py`](serve.py) | Evaluation runtime & MCP bridge | WebSocket harness server (`serve.py`) and local MCP tool discovery/execution bridge (`taskbridge.py`). |

---

## Configuration (`submission.yaml`)

```yaml
name: hypereng-ple
model_api: google-cloud/gemini-4-neon
env:
  MAX_OUTPUT_TOKENS: "32000"
  REASONING_EFFORT: "high"
  HYPERENG_CACHE_PREFIX: "1"
  HYPERENG_VERIFY_PASSES: "2"
  HYPERENG_MAX_TURNS: "105"
```

---

## Repository Structure

```text
hypereng-ple/
├── harness.py                     # Multi-phase agent loop & independent verifier
├── serve.py                       # WebSocket harness entrypoint
├── taskbridge.py                  # MCP & workspace bridge
├── submission.yaml                # Official PLE runtime & model configuration
├── requirements.txt               # Python scientific & engineering dependencies
├── hypereng/
│   ├── disciplines.py             # 4-discipline engineering router & standards
│   ├── pareto.py                  # Cache prefix, adaptive reasoning & compaction
│   ├── memory.py                  # Anchor index for long-horizon reasoning
│   ├── tools.py                   # Scientific compute, PDF/XLSX/DXF/IFC4 & verifiers
│   └── protocols/
│       ├── workflow_fsm.json
│       ├── policy_gates.json
│       └── compliance_manifest.schema.json
├── tests/
│   ├── test_hypereng_core.py      # Core router, memory & pareto unit tests
│   ├── test_validators_e2e.py     # End-to-end validator & deliverable checks
│   └── test_v5_all_28_tasks.py    # V5 deterministic verifier coverage tests
├── artifacts/                     # Unpacked dev task artifacts (29/29 usable)
└── scripts/
    └── generate_writeup_assets.py # Technical figure generator
```

---

## Verification & Reproducibility

Run the unit and validator test suites locally:

```bash
python3 -m pytest -q
```

Run the official PLE Competition Kit checks (`ple-kit`):

```bash
kit check .
kit artifacts .
```

Verified `kit check` status on the submitted configuration:
- `submission.yaml`: `hypereng-ple` (`google-cloud/gemini-4-neon`, egress `none`; same `MODEL_*` / `OPENAI_*` contract verified via `kit check`) — **PASS**
- `files`: `21` files — **PASS**
- `build`: bundle `214 MiB` — **PASS**
- `model`, `listen`, `smoke`, `mcp` — **PASS**
- `artifacts`: `29 of 29` dev tasks usable — **ready to submit**

---

## License

Licensed under the [Apache License 2.0](LICENSE).
