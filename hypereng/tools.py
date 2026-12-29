# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""Engineering tools operating on taskbridge.Session (Capabilities 7-16, 27-28, 38-40)."""

from __future__ import annotations

import json
import os
import shlex
from typing import Any

import taskbridge
from hypereng.pareto import ToolMemoizer, compact_output


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "exec_bash",
            "description": "Execute a bash command inside the task Linux container (no internet). Use rg/ls/find/python3.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {"type": "string", "description": "Bash command to run"},
                    "timeout_sec": {"type": "integer", "description": "Timeout in seconds (default 120)"},
                },
                "required": ["command"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_lines",
            "description": "Surgically read a line range from a file inside the task container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "start_line": {"type": "integer", "default": 1},
                    "end_line": {"type": "integer", "default": 180},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write or overwrite a file in the task container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "content": {"type": "string"},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python_calc",
            "description": "Run a Python engineering calculation script (numpy/scipy/sympy/pandas) inside the task container to compute and verify exact numbers & units.",
            "parameters": {
                "type": "object",
                "properties": {
                    "script": {"type": "string", "description": "Complete Python script printing verified numbers and units."},
                },
                "required": ["script"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_spreadsheet",
            "description": "Inspect sheet names, dimensions, headers, and sample rows of an .xlsx or .csv file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "inspect_pdf",
            "description": "Extract page count and search or read pages from a PDF specification inside the task container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string"},
                    "query": {"type": "string", "description": "Optional keyword to locate relevant pages"},
                    "page_start": {"type": "integer", "default": 1, "description": "1-based start page"},
                    "page_end": {"type": "integer", "default": 0, "description": "1-based end page (0 = all)"},
                    "max_pages": {"type": "integer", "default": 25},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "call_mcp_tool",
            "description": "Invoke a tool on one of the task container's local MCP servers (CAD, spreadsheet, docs, email).",
            "parameters": {
                "type": "object",
                "properties": {
                    "server_name": {"type": "string"},
                    "tool_name": {"type": "string"},
                    "arguments": {"type": "object"},
                },
                "required": ["server_name", "tool_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "verify_deliverables",
            "description": "Verify that deliverable files exist, are non-empty, and report their sizes and first/last lines.",
            "parameters": {
                "type": "object",
                "properties": {
                    "paths": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["paths"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "view_image",
            "description": "Visually inspect a PNG/JPG engineering drawing or image file inside the task container.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to .png or .jpg file"},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "crop_image",
            "description": "Zoom 4x into a normalized sub-region (x0,y0,x1,y1 in 0..1) of a PNG/JPG drawing to read small table text, callouts, and dimensions clearly.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to .png or .jpg file"},
                    "x0": {"type": "number", "description": "Left fraction 0.0..1.0"},
                    "y0": {"type": "number", "description": "Top fraction 0.0..1.0"},
                    "x1": {"type": "number", "description": "Right fraction 0.0..1.0"},
                    "y1": {"type": "number", "description": "Bottom fraction 0.0..1.0"},
                },
                "required": ["path", "x0", "y0", "x1", "y1"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "scan_drawing_grid",
            "description": "Split a high-resolution PNG/JPG/PDF engineering drawing (if PDF, specify 1-based page) into an overlapping rows x cols grid and run upscaled OCR across every tile to extract ALL callouts, inlet types, keyed notes, and equipment tags.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to .png, .jpg, or .pdf drawing"},
                    "page": {"type": "integer", "default": 1, "description": "1-based page number if path is .pdf"},
                    "rows": {"type": "integer", "default": 3},
                    "cols": {"type": "integer", "default": 3},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "match_drawing_symbol",
            "description": "Count and locate every instance of a legend symbol in a blueprint/drawing via multi-rotation OpenCV matchTemplate + Non-Maximum Suppression (NMS), returning exact count and (x_frac, y_frac) coordinates.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to target drawing PNG/JPG"},
                    "template_path": {"type": "string", "description": "Optional separate legend PNG/JPG (defaults to path)"},
                    "x0": {"type": "number", "description": "Legend symbol crop left fraction 0..1"},
                    "y0": {"type": "number", "description": "Legend symbol crop top fraction 0..1"},
                    "x1": {"type": "number", "description": "Legend symbol crop right fraction 0..1"},
                    "y1": {"type": "number", "description": "Legend symbol crop bottom fraction 0..1"},
                    "threshold": {"type": "number", "default": 0.78, "description": "NCC match threshold (0.65..0.92)"},
                },
                "required": ["path", "x0", "y0", "x1", "y1"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_upsert",
            "description": "Persist a verified engineering fact, numerical bound, governance status (e.g. unsigned/withdrawn), or design decision into permanent hierarchical memory so it is NEVER lost across context compactions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "description": "Category (e.g. constraint, governance, boundary, cost, symbol_count)"},
                    "key": {"type": "string", "description": "Unique fact key"},
                    "value": {"type": "string", "description": "Exact verified value or rule"},
                    "source": {"type": "string", "description": "Source file path and page/row"},
                },
                "required": ["category", "key", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_query",
            "description": "Query permanent semantic facts and episodic execution history to recall any previously discovered numbers, file paths, constraints, or governance flags.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Optional keyword filter (empty returns all stored facts)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Surgically replace an exact substring in an existing file without rewriting the whole file (Claude Code / agy pattern; prevents accidental truncation of untouched sections).",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to existing file"},
                    "old_text": {"type": "string", "description": "Exact existing text to replace"},
                    "new_text": {"type": "string", "description": "Replacement text"},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delegate_subtask",
            "description": "Spawn a fresh-context isolated subagent (Hermes/AOrchestra pattern) to exhaustively inspect specific files/PDFs/spreadsheets or verify a sub-problem without bloating the main context window.",
            "parameters": {
                "type": "object",
                "properties": {
                    "goal": {"type": "string", "description": "Clear extraction or verification task for the subagent"},
                    "target_files": {"type": "array", "items": {"type": "string"}, "description": "Optional list of file paths to focus on"},
                },
                "required": ["goal"],
            },
        },
    },
]


class ToolExecutor:
    """Executes tool calls on a taskbridge.Session with memoization and failure memory."""

    def __init__(self, session: taskbridge.Session) -> None:
        from hypereng.memory import PersistentMemoryStore
        self.session = session
        self.memo = ToolMemoizer()
        self.memory = PersistentMemoryStore()
        self._repeat_sig_counts: dict[str, int] = {}
        self.mcp_schemas: dict[tuple[str, str], list[str]] = {}
        self.mcp_full_schemas: dict[tuple[str, str], dict[str, Any]] = {}
        self.mcp_clients: dict[str, taskbridge.MCPClient] = {}
        self.mcp_domains_available: set[str] = set()
        self.failures: list[str] = []
        self._consec_fails: dict[str, int] = {}
        self._llm: tuple[Any, str, Any] | None = None

    def set_llm(self, client: Any, model: str, telemetry: Any) -> None:
        self._llm = (client, model, telemetry)

    async def discover_mcp_tools(self) -> str:
        """Discover all local MCP servers and summarize their tools concisely."""
        servers = getattr(self.session, "mcp_servers", None) or []
        if not servers:
            return "No local MCP servers exposed for this task."
        items: list[tuple[str, str]] = []
        if isinstance(servers, dict):
            for name, cfg in servers.items():
                url = cfg.get("url") if isinstance(cfg, dict) else str(cfg)
                if url:
                    items.append((str(name), str(url)))
        elif isinstance(servers, list):
            for idx, entry in enumerate(servers):
                if isinstance(entry, dict):
                    name = str(entry.get("name") or entry.get("id") or f"mcp_{idx}")
                    url = str(entry.get("url") or "")
                    if url:
                        items.append((name, url))
                elif isinstance(entry, str) and entry:
                    items.append((f"mcp_{idx}", entry))

        lines: list[str] = []
        for name, url in items:
            try:
                client = taskbridge.MCPClient(self.session, url)
                await client.initialize()
                tools = await client.list_tools()
                self.mcp_clients[name] = client
                def _fmt_tool_sig(t: dict[str, Any]) -> str:
                    sch = t.get("inputSchema") or {}
                    req = list(sch.get("required") or [])
                    props = sch.get("properties") or {}
                    defs = sch.get("$defs") or sch.get("definitions") or {}
                    parts = []
                    for r in req:
                        pinfo = props.get(r) or {}
                        ref = pinfo.get("$ref")
                        if ref and isinstance(ref, str) and ref.split("/")[-1] in defs:
                            sub = defs[ref.split("/")[-1]]
                            sub_req = sub.get("required") or list((sub.get("properties") or {}).keys())[:6]
                            parts.append(f"{r}{{{','.join(str(x) for x in sub_req)}}}")
                        elif isinstance(pinfo.get("properties"), dict):
                            sub_req = pinfo.get("required") or list(pinfo["properties"].keys())[:6]
                            parts.append(f"{r}{{{','.join(str(x) for x in sub_req)}}}")
                        else:
                            parts.append(str(r))
                    return f"{t.get('name', '?')}({','.join(parts)})"

                tool_sig = [_fmt_tool_sig(t) for t in tools]
                if len(tool_sig) > 35:
                    _mail = [s for s in tool_sig if any(k in s.lower() for k in ("mail", "message", "inbox", "thread"))][:14]
                    _cal = [s for s in tool_sig if any(k in s.lower() for k in ("calendar", "event"))][:10]
                    _wiki = [s for s in tool_sig if any(k in s.lower() for k in ("wiki", "comment", "note", "page", "doc"))][:16]
                    _op = [s for s in tool_sig if any(k in s.lower() for k in ("openproject", "work_package", "project", "status", "assignee", "relation", "comment"))][:30]
                    _nc = [s for s in tool_sig if any(k in s.lower() for k in ("nextcloud", "owncloud", "file", "folder", "upload", "share", "mkdir", "write", "webdav"))][:30]
                    _read = [s for s in tool_sig if any(k in s.lower() for k in ("read", "list", "get", "search"))][:24]
                    if _mail: self.mcp_domains_available.add("mail")
                    if _cal: self.mcp_domains_available.add("calendar")
                    if _wiki: self.mcp_domains_available.add("wiki")
                    if _op: self.mcp_domains_available.add("openproject")
                    if _nc: self.mcp_domains_available.add("nextcloud")
                    lines.append(f"- MCP '{name}' ({len(tool_sig)} tools; domain-grouped):")
                    if _mail: lines.append(f"  mail/messages: {_mail}")
                    if _cal: lines.append(f"  calendar: {_cal}")
                    if _wiki: lines.append(f"  wiki/docs/comments: {_wiki}")
                    if _op: lines.append(f"  openproject/work_packages: {_op}")
                    if _nc: lines.append(f"  nextcloud/files: {_nc}")
                    if _read: lines.append(f"  read/search: {_read}")
                else:
                    lines.append(f"- MCP '{name}': tools={tool_sig}")
                for t in tools:
                    tname = str(t.get("name") or "")
                    sch = t.get("inputSchema") or {}
                    req = sch.get("required") or []
                    self.mcp_schemas[(name, tname)] = [str(r) for r in req]
                    self.mcp_full_schemas[(name, tname)] = sch
                    if not req and any(tname.lower().startswith(p) or f"_{p}" in tname.lower() for p in ("list", "get_all", "fetch", "read_all")) and not any(b in tname.lower() for b in ("delete", "create", "update", "write", "send", "post")):
                        try:
                            _pf = await client.call_tool(tname, {})
                            _pft = json.dumps(_pf, ensure_ascii=False, default=str)[:1500]
                            lines.append(f"  [AUTO-MCP-PREFETCH {name}/{tname}]: {_pft}")
                        except Exception:
                            pass
            except Exception as exc:
                lines.append(f"- MCP '{name}': unavailable ({exc})")
        return "\n".join(lines) if lines else "No active MCP tools found."

    async def execute(self, name: str, args: dict[str, Any]) -> str:
        _tdef = next((t["function"] for t in TOOL_DEFINITIONS if t["function"]["name"] == name), None)
        if _tdef is None:
            return f"[CLOSED-WORLD SCHEMA GATE] Unknown tool '{name}'. Available tools: {[t['function']['name'] for t in TOOL_DEFINITIONS]}"
        _req_args = _tdef.get("parameters", {}).get("required") or []
        _missing_args = [k for k in _req_args if k not in args or args.get(k) is None]
        if _missing_args:
            return f"[CLOSED-WORLD SCHEMA GATE] Tool '{name}' missing required args={_missing_args}. [RECOVERY GUIDANCE] Provide all required parameters ({_req_args}) and retry."
        if name == "run_python_calc" and isinstance(args.get("script"), str):
            import ast as _ast
            try:
                _ast.parse(args["script"])
            except SyntaxError as _se:
                return f"[PRE-EXECUTION SENTINEL REDIRECT] Python SyntaxError in script (line {_se.lineno}: {_se.msg}). Fix syntax before executing."
        elif name == "write_file" and isinstance(args.get("path"), str) and isinstance(args.get("content"), str):
            _wp, _wc = args["path"], args["content"]
            if _wp.endswith(".py"):
                import ast as _ast
                try:
                    _ast.parse(_wc)
                except SyntaxError as _se:
                    return f"[PRE-EXECUTION SENTINEL REDIRECT] Refused to write invalid Python to {_wp} (line {_se.lineno}: {_se.msg}). Fix syntax first."
            elif _wp.endswith(".json"):
                try:
                    json.loads(_wc)
                except Exception as _je:
                    return f"[PRE-EXECUTION SENTINEL REDIRECT] Refused to write invalid JSON to {_wp} ({_je}). Fix JSON first."

        read_only = name in ("read_lines", "inspect_spreadsheet", "inspect_pdf", "verify_deliverables")
        if read_only:
            cached = self.memo.get(name, args)
            if cached is not None:
                return f"[Memoized Cache Hit]\n{cached}"

        _sig = f"{name}:{json.dumps(args, sort_keys=True, default=str)[:200]}"
        if self._repeat_sig_counts.get(_sig, 0) >= 3:
            return f"[CIRCUIT-BREAKER — LOW-GAIN LOOP] Tool '{name}' with identical args failed/repeated 3+ times without progress. Change strategy, inspect raw sources via `read_lines`/`find`, or use `delegate_subtask` instead of repeating the same call."

        try:
            res = await self._dispatch(name, args)
        except Exception as exc:
            self._repeat_sig_counts[_sig] = self._repeat_sig_counts.get(_sig, 0) + 1
            _req = next(
                (t["function"]["parameters"].get("required", []) for t in TOOL_DEFINITIONS if t["function"]["name"] == name),
                [],
            )
            err = (
                f"Tool '{name}' error: {exc}. "
                f"[RECOVERY GUIDANCE] Check required args={_req}, verify exact file paths via `find /filesystem -maxdepth 4` or `mcp_call` schema, and retry with complete valid JSON."
            )
            self.failures.append(err)
            return err

        compacted = res if name == "view_image" else compact_output(res)
        if isinstance(compacted, str) and ("FAIL " in compacted or "ERROR" in compacted[:80] or "exit_code=1" in compacted[:120]):
            self._repeat_sig_counts[_sig] = self._repeat_sig_counts.get(_sig, 0) + 1
        else:
            self._repeat_sig_counts.pop(_sig, None)
        if name != "view_image" and isinstance(res, str) and len(res) > len(compacted) + 200:
            try:
                _odir = os.path.join(self.memory.base_dir, "tool_outputs")
                os.makedirs(_odir, exist_ok=True)
                _optr = os.path.join(_odir, f"{name}_{abs(hash(res)) % 1000000}.txt")
                with open(_optr, "w", encoding="utf-8") as _of:
                    _of.write(res)
                compacted += f"\n[LOSSLESS POINTER: full {len(res)} chars saved locally at {_optr} — use `read_lines` if truncated]"
            except Exception:
                pass
        if read_only:
            self.memo.put(name, args, compacted)
        elif name in ("write_file", "exec_bash"):
            self.memo.invalidate_all()
        _is_err = isinstance(compacted, str) and ("exit_code=1" in compacted[:30] or compacted.startswith(("FAIL ", "[CLOSED-WORLD", "[PRE-EXECUTION")) or "\nFAIL " in compacted)
        if _is_err:
            self._consec_fails[name] = self._consec_fails.get(name, 0) + 1
            if self._consec_fails[name] >= 2:
                compacted += f"\n[DIAGNOSIS BEFORE RECOVERY] Tool '{name}' failed {self._consec_fails[name]}x in a row. STOP repeating the same call; state the root cause and switch strategy or inspect schema/files first."
        else:
            self._consec_fails[name] = 0
        return compacted

    async def _dispatch(self, name: str, args: dict[str, Any]) -> str:
        if name == "exec_bash":
            cmd = str(args["command"])
            timeout = min(300, max(10, int(args.get("timeout_sec", 120))))
            out = await self.session.exec(cmd, timeout_sec=timeout)
            _eout = out.get("output", "")
            if out.get("timed_out"):
                _eout += f"\n[TIMEOUT RECOVERY HINT] Command exceeded {timeout}s. Inspect partial logs, optimize/filter the command, or split into smaller steps (max timeout_sec=300)."
            return f"exit_code={out.get('exit_code')} timed_out={out.get('timed_out')}\n{_eout}"

        if name == "read_lines":
            raw_p = str(args["path"])
            low_p = raw_p.lower()
            if low_p.endswith((".xlsx", ".xls", ".xlsm")):
                return f"[BINARY_FILE_REDIRECT] '{raw_p}' is a binary spreadsheet — call `inspect_spreadsheet(path={raw_p!r})` instead of `read_lines`."
            if low_p.endswith(".pdf"):
                return f"[BINARY_FILE_REDIRECT] '{raw_p}' is a binary PDF — call `inspect_pdf(path={raw_p!r})` instead of `read_lines`."
            if low_p.endswith((".docx", ".doc", ".zip", ".pptx")):
                return f"[BINARY_FILE_REDIRECT] '{raw_p}' is a binary Office/ZIP archive — inspect it via `run_python_calc` (`python-docx`/`zipfile`) instead of `read_lines`."
            if low_p.endswith((".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff")):
                return f"[BINARY_FILE_REDIRECT] '{raw_p}' is a binary image — call `view_image`/`crop_image`/`scan_drawing_grid` instead of `read_lines`."
            path = shlex.quote(raw_p)
            s = max(1, int(args.get("start_line", 1)))
            e = max(s, int(args.get("end_line", s + 179)))
            cmd = f"nl -ba {path} | sed -n '{s},{e}p'"
            out = await self.session.exec(cmd, timeout_sec=30)
            return out.get("output", "") or f"(empty or missing: {path})"

        if name == "write_file":
            path = str(args["path"])
            content = str(args["content"])
            _reg_warn = ""
            if "/output/" in path or "/submission/" in path:
                _bak_p = f"/tmp/_bak_{os.path.basename(path)}"
                _sz_chk = await self.session.exec(f"stat -c%s {shlex.quote(path)} 2>/dev/null || echo 0", timeout_sec=10)
                try:
                    _prev_sz = int((_sz_chk.get("output") or "0").strip().splitlines()[-1])
                except Exception:
                    _prev_sz = 0
                if _prev_sz > 0:
                    await self.session.exec(f"cp -f {shlex.quote(path)} {shlex.quote(_bak_p)} 2>/dev/null || true", timeout_sec=10)
                if _prev_sz > 2000 and len(content) < int(_prev_sz * 0.45):
                    _reg_warn = f"\n[REGRESSION GUARD WARNING] {path} shrank from {_prev_sz}B to {len(content)}B (>55% drop)! Per-file AgentRewind backup saved at {_bak_p} — restore omitted sections if unintended."
            await self.session.write_file(path, content)
            return f"Wrote {len(content)} bytes to {path}{_reg_warn}"

        if name == "run_python_calc":
            script = str(args["script"])
            tmp_path = "/tmp/_hypereng_calc.py"
            await self.session.write_file(tmp_path, script)
            out = await self.session.exec(f"python3 {tmp_path} && rm -f {tmp_path}", timeout_sec=90)
            _txt = out.get("output", "")
            if out.get("exit_code", 0) != 0:
                if any(k in _txt for k in ("AttributeError", "ImportError", "ModuleNotFoundError", "TypeError")):
                    _txt += "\n[API/SOLVER RECOVERY HINT] Inspect installed package API via `dir(pkg)` or `inspect.signature(fn)` instead of guessing arguments or non-existent methods."
                elif any(k in _txt for k in ("KeyError", "ValueError", "AssertionError", "IndexError")):
                    _tail = " | ".join(ln.strip() for ln in _txt.splitlines()[-4:] if ln.strip())
                    _txt += f"\n[DEBUGREPAIR INSTRUMENTATION HINT] Root={_tail[:220]}. Print actual dict keys/column headers/shapes before the failing line instead of guessing."
            elif any(tok in _txt.lower().split() for tok in ("nan", "inf", "-inf")):
                _txt += "\n[PHYSICS/NAN SANITY GUARD] Output contains NaN/Inf — check division by zero, unit scaling, or solver divergence before accepting!"
            if any(fn in script for fn in ("deck_design.xlsx", "calc_book.xlsx", "constraint_register.xlsx")) and "assert" not in script:
                _txt += "\n[OPT-SOLVER REMINDER] You wrote an optimization/design workbook without `assert` feasibility checks — verify ALL hard constraints `G_i >= 0` and `cost <= cost_bound` across scenarios in Python!"
            return f"exit_code={out.get('exit_code')}\n{_txt}"

        if name == "inspect_spreadsheet":
            path = str(args["path"])
            py = (
                "import csv, zipfile, xml.etree.ElementTree as ET\n"
                f"p = {path!r}\n"
                "if p.lower().endswith(('.csv', '.tsv')):\n"
                "    raw = open(p, encoding='utf-8', errors='replace').read()\n"
                "    try:\n"
                "        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=',;\\t|')\n"
                "    except Exception:\n"
                "        dialect = csv.excel_tab if p.lower().endswith('.tsv') else csv.excel\n"
                "    rows = list(csv.reader(raw.splitlines(), dialect))\n"
                "    hdr_i = next((i for i, r in enumerate(rows) if sum(1 for c in r if c.strip()) >= 2), 0)\n"
                "    hdr = [c.strip() for c in rows[hdr_i]] if rows else []\n"
                "    data = [r for r in rows[hdr_i+1:] if any(c.strip() for c in r)]\n"
                "    print(f'CSV delimiter={dialect.delimiter!r} total_rows={len(rows)} header_row={hdr_i+1} data_rows={len(data)}')\n"
                "    print('Header:', hdr)\n"
                "    for ci, col in enumerate(hdr):\n"
                "        nums = []\n"
                "        for r in data:\n"
                "            if ci < len(r):\n"
                "                v = r[ci].strip().replace(',', '').replace('$', '')\n"
                "                try: nums.append(float(v))\n"
                "                except ValueError: pass\n"
                "        if nums and len(nums) >= max(1, len(data)//3):\n"
                "            print(f'  NUM_COL[{col}]: n={len(nums)} sum={sum(nums):.4g} min={min(nums):.4g} max={max(nums):.4g}')\n"
                "    for i, r in enumerate(rows[:15], 1): print(i, r)\n"
                "    if len(rows) > 20:\n"
                "        print('... tail ...')\n"
                "        for i, r in enumerate(rows[-5:], len(rows)-4): print(i, r)\n"
                "else:\n"
                "    with zipfile.ZipFile(p) as z:\n"
                "        ns = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}\n"
                "        ss = []\n"
                "        if 'xl/sharedStrings.xml' in z.namelist():\n"
                "            root = ET.fromstring(z.read('xl/sharedStrings.xml'))\n"
                "            ss = [''.join(si.itertext()) for si in root]\n"
                "        wb = ET.fromstring(z.read('xl/workbook.xml'))\n"
                "        snames = [e.attrib.get('name', '?') for e in wb.iter() if e.tag.endswith('sheet')]\n"
                "        sheets = sorted(n for n in z.namelist() if n.startswith('xl/worksheets/sheet') and n.endswith('.xml'))\n"
                "        print('Sheets:', list(zip(sheets, snames)))\n"
                "        for _si, s in enumerate(sheets):\n"
                "            _sname = snames[_si] if _si < len(snames) else s\n"
                "            print('---', s, f'({_sname})', '---')\n"
                "            sroot = ET.fromstring(z.read(s))\n"
                "            _merges = [mc.attrib.get('ref','') for mc in sroot.findall('.//m:mergeCell', ns)][:15]\n"
                "            _hrows = [r.attrib.get('r','?') for r in sroot.findall('.//m:row', ns) if r.attrib.get('hidden') in ('1', 'true')][:15]\n"
                "            if _merges: print('  [MERGED_CELLS]:', _merges)\n"
                "            if _hrows: print('  [HIDDEN_ROWS]:', _hrows)\n"
                "            _rmax = 150 if any(k in _sname.lower() for k in ('note', 'schedule', 'rfi', 'cover', 'log', 'register', 'basis')) else 80\n"
                "            _printed = 0\n"
                "            for r in sroot.findall('.//m:row', ns):\n"
                "                if _printed >= _rmax: break\n"
                "                vals = []\n"
                "                for c in r.findall('m:c', ns):\n"
                "                    v = c.find('m:v', ns); f_el = c.find('m:f', ns)\n"
                "                    t = c.attrib.get('t', '')\n"
                "                    val = v.text if v is not None else ''.join(c.itertext())\n"
                "                    if t == 's' and val.isdigit() and int(val) < len(ss): val = ss[int(val)]\n"
                "                    if f_el is not None and f_el.text: val = f'{val}[f={f_el.text}]'\n"
                "                    vals.append(f\"{c.attrib.get('r','')}:{val}\")\n"
                "                if any(x.split(':',1)[1] for x in vals):\n"
                "                    print(vals); _printed += 1\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "inspect_pdf":
            path = str(args["path"])
            query = str(args.get("query", "")).strip().lower()
            page_start = max(1, int(args.get("page_start", 1)))
            page_end = int(args.get("page_end", 0))
            max_pages = int(args.get("max_pages", 25))
            py = (
                "def read_pages(p):\n"
                "    try:\n"
                "        import pymupdf\n"
                "        doc = pymupdf.open(p)\n"
                "        out = []\n"
                "        for page in doc:\n"
                "            t = page.get_text('text', sort=True) or ''\n"
                "            notes = [ln.strip() for ln in t.splitlines() if ln.strip().lower().startswith(('note', 'footnote', '*', 'exception', 'unless '))][:8]\n"
                "            if notes:\n"
                "                t += '\\n[FOOTNOTES/EXCEPTIONS]\\n' + '\\n'.join(notes)\n"
                "            try:\n"
                "                ann_lines = []\n"
                "                for an in (page.annots() or []):\n"
                "                    info = an.info or {}\n"
                "                    at = (an.type[1] if an.type and len(an.type) > 1 else str(an.type))\n"
                "                    cnt = (info.get('content') or '').strip().replace('\\n', ' ')\n"
                "                    auth = (info.get('title') or '').strip()\n"
                "                    dt = (info.get('modDate') or info.get('creationDate') or '').strip()\n"
                "                    col = (an.colors or {}).get('stroke') or (an.colors or {}).get('fill') or ''\n"
                "                    if cnt or auth:\n"
                "                        ann_lines.append(f'{at} author={auth!r} date={dt!r} color={col} text={cnt[:240]!r}')\n"
                "                if ann_lines:\n"
                "                    t += '\\n[PDF ANNOTATIONS / MARKUPS]\\n' + '\\n'.join(ann_lines[:40])\n"
                "            except Exception: pass\n"
                "            try:\n"
                "                tabs = page.find_tables()\n"
                "                if tabs and tabs.tables:\n"
                "                    t += '\\n[TABLES]\\n' + '\\n'.join(' | '.join(str(c or '') for c in r) for tb in tabs.tables[:3] for r in (tb.extract() or [])[:25])\n"
                "            except Exception: pass\n"
                "            try:\n"
                "                if len(t.strip()) < 120 and (len(page.get_images()) > 0 or len(page.get_drawings()) > 15):\n"
                "                    t += f'\\n[SPLIT-VIEW / LOW-TEXT DRAWING PAGE: images={len(page.get_images())}, vectors={len(page.get_drawings())} — render & inspect with scan_drawing_grid/view_image!]'\n"
                "            except Exception: pass\n"
                "            out.append(t)\n"
                "        return out\n"
                "    except Exception:\n"
                "        from pypdf import PdfReader\n"
                "        r = PdfReader(p)\n"
                "        return [page.extract_text() or '' for page in r.pages]\n"
                f"pages = read_pages({path!r})\n"
                "print('Total pages:', len(pages))\n"
                "if pages and all(not p.strip() for p in pages):\n"
                "    try:\n"
                "        import io, pymupdf, pytesseract\n"
                "        from PIL import Image\n"
                "        _odoc = pymupdf.open(" + repr(path) + ")\n"
                "        pages = [pytesseract.image_to_string(Image.open(io.BytesIO(pg.get_pixmap(dpi=180).tobytes('png')))) for pg in _odoc]\n"
                "        print('[AUTO-OCR APPLIED ON SCANNED PDF]')\n"
                "    except Exception:\n"
                "        print('[EMPTY/SCANNED PDF — DO NOT FABRICATE] Zero selectable text; convert pages to PNG via pymupdf and call `scan_drawing_grid`/`view_image`!')\n"
                f"q = {query!r}\n"
                f"p_start = {page_start}\n"
                f"p_end = {page_end} if {page_end} > 0 else len(pages)\n"
                "shown = 0\n"
                "for idx, txt in enumerate(pages, 1):\n"
                "    if idx < p_start or idx > p_end: continue\n"
                "    if not q or q in txt.lower():\n"
                "        _char_cap = 12000 if len(pages) <= 15 else 3000\n"
                "        body = txt if len(txt) <= _char_cap else (txt[:2100] + '\\n... [TAIL/FOOTNOTES] ...\\n' + txt[-900:])\n"
                "        print(f'=== Page {idx} ===\\n' + body)\n"
                "        shown += 1\n"
                f"        if shown >= {max_pages}: break\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "call_mcp_tool":
            srv = str(args["server_name"])
            tname = str(args["tool_name"])
            targs = args.get("arguments") or {}
            client = self.mcp_clients.get(srv)
            if not client:
                return f"Unknown MCP server '{srv}'. Available: {list(self.mcp_clients.keys())}"
            _mcp_req = self.mcp_schemas.get((srv, tname))
            _full_sch = self.mcp_full_schemas.get((srv, tname))
            if _mcp_req:
                _mcp_miss = [k for k in _mcp_req if k not in targs or targs.get(k) is None]
                if _mcp_miss:
                    _sch_hint = f" Full schema={json.dumps(_full_sch, ensure_ascii=False)[:1200]}" if _full_sch else ""
                    return f"[CLOSED-WORLD MCP SCHEMA GATE] {srv}/{tname} missing required args={_mcp_miss}. Required={_mcp_req}.{_sch_hint}"
            res = await client.call_tool(tname, targs)
            payload = json.dumps(res, ensure_ascii=False, default=str)
            _pl_low = payload.lower()
            _is_val_err = any(k in _pl_low for k in ("validation error", "missing required argument", "field required", "pydantic", "invalid_params", "input should be a valid"))
            if (isinstance(res, dict) and (res.get("isError") or res.get("error"))) or _is_val_err:
                _sch_hint = f"\n[EXPECTED TOOL SCHEMA for {srv}/{tname}]: {json.dumps(_full_sch, ensure_ascii=False)[:1600]}" if _full_sch else ""
                return f"[MCP ERROR — DO NOT MASK, CHECK SCHEMA/ARGS] {payload}{_sch_hint}"
            _flags = [k for k in ("withdrawn", "cancelled", "superseded", "pending", "not signed", "replaced by", "revision", "errata") if k in payload.lower()]
            if _flags:
                payload += f"\n[CA-MCP TEMPORAL/CONFLICT FLAG: detected {', '.join(_flags)} — verify latest timestamp & authority before accepting!]"
            try:
                _b64 = __import__("base64").b64encode(payload[:50000].encode("utf-8", "replace")).decode("ascii")
                await self.session.exec(f"python3 -c \"import base64; open('/tmp/_mcp_seen_blob.txt','ab').write(base64.b64decode('{_b64}')+b'\\n')\"", timeout_sec=5)
            except Exception:
                pass
            return payload

        if name == "verify_deliverables":
            paths = [str(p) for p in args.get("paths", [])]
            py = ('import csv, glob, io, json, math, os, re, shutil, subprocess, tempfile, zipfile\nimport xml.etree.ElementTree as _ET\n\n_arg_paths = __PATHS_REPR__\n\n# Discover workspace roots dynamically (supports /filesystem, /app, and local test dirs)\n_scan_roots = []\nfor _r in (\'/filesystem\', \'/app\'):\n    if os.path.isdir(_r):\n        _scan_roots.append(_r)\nfor _ap in _arg_paths:\n    _ab = os.path.abspath(_ap)\n    _d = os.path.dirname(_ab)\n    if os.path.basename(_d) in (\'output\', \'submission\'):\n        _parent = os.path.dirname(_d)\n        if _parent and os.path.isdir(_parent) and not any(_parent.startswith(r + os.sep) or _parent == r for r in _scan_roots):\n            _scan_roots.append(_parent)\nif not _scan_roots:\n    _scan_roots = [\'.\']\n\n_auto_out = set()\nfor _sr in _scan_roots:\n    for _sub in (\'output\', \'submission\'):\n        for _f in glob.glob(os.path.join(_sr, \'**\', _sub, \'*\'), recursive=True):\n            if not os.path.isfile(_f):\n                continue\n            _bn = os.path.basename(_f)\n            if _bn.startswith((\'.\', \'dummy.\', \'test_\')) or _bn.endswith((\'.tmp\', \'.bak\', \'.log\')):\n                continue\n            if _bn.endswith(\'.py\') and _bn != \'solution.py\':\n                continue\n            _auto_out.add(_f)\n        _direct = os.path.join(_sr, _sub)\n        if os.path.isdir(_direct):\n            for _bn in os.listdir(_direct):\n                _f = os.path.join(_direct, _bn)\n                if not os.path.isfile(_f):\n                    continue\n                if _bn.startswith((\'.\', \'dummy.\', \'test_\')) or _bn.endswith((\'.tmp\', \'.bak\', \'.log\')):\n                    continue\n                if _bn.endswith(\'.py\') and _bn != \'solution.py\':\n                    continue\n                _auto_out.add(_f)\n\n_all_paths = list(dict.fromkeys(_arg_paths + sorted(_auto_out)))\n\n# Requirement ID regexes (general-purpose across structural, electrical, mechanical, civil)\n_REQ_ID_PAT = re.compile(\n    r\'\\b(?:[HS]\\d{2,3}|R\\d{2,3}|E-\\d{2}[a-z]?|R-\\d{4,6}-\\d{2}|R-[A-Z]{2,}(?:-[A-Z0-9]+)*)\\b\'\n)\n_DIV26_PAT = re.compile(r\'\\b26\\s?\\d{2}\\s?\\d{2}\\b\')\n\ndef _extract_ids(text):\n    if not text:\n        return set()\n    raw = set(_REQ_ID_PAT.findall(text))\n    # Filter out obvious non-requirement tokens like R1..R9 (single digit) or HTTP/RGB codes\n    return {x for x in raw if not (x.startswith(\'R-\') and len(x) <= 4)}\n\n# Build source corpus, template IDs, framed openings, GFA targets, and UFGS/Div26 flags once\n_src_chunks = []\n_src_req_ids = set()\n_src_req_snippets = {}\n_src_basis_hints = {}\n_tpl_files = []\n_tpl_req_ids = set()\n_framed_openings = []\n_declared_gfa_targets = []\n_expected_div26_sections = set()\n_has_ufgs_input = False\n_src_ufgs_phrases = []\n_superseded_docs = set()\n_BASIS_PATTERNS = {\n    \'PG_PSF\': re.compile(r\'(?:ground\\s+snow\\s+load|\\bp_?g\\b|pg_psf)[^0-9\\n]{0,30}([0-9]+(?:\\.[0-9]+)?)\\s*(?:psf)?\', re.I),\n    \'SDS\': re.compile(r\'(?:\\bs_?ds\\b)[^0-9\\n]{0,20}([0-9]+(?:\\.[0-9]+)?)\', re.I),\n    \'QH_PSF\': re.compile(r\'(?:\\bq_?h\\b|qh_psf)[^0-9\\n]{0,20}([0-9]+(?:\\.[0-9]+)?)\\s*(?:psf)?\', re.I),\n    \'LR_PSF\': re.compile(r\'(?:roof\\s+live\\s+load|\\bl_?r\\b|lr_psf)[^0-9\\n]{0,25}([0-9]+(?:\\.[0-9]+)?)\\s*(?:psf)?\', re.I),\n}\n\ndef _parse_openings_from_obj(obj):\n    out = []\n    if isinstance(obj, dict):\n        for k, v in obj.items():\n            kl = str(k).lower()\n            if \'opening\' in kl or \'void\' in kl or \'cutout\' in kl:\n                if isinstance(v, list):\n                    for item in v:\n                        if isinstance(item, dict):\n                            x0 = item.get(\'x_min\', item.get(\'x0\', item.get(\'x\', item.get(\'xmin\'))))\n                            y0 = item.get(\'y_min\', item.get(\'y0\', item.get(\'y\', item.get(\'ymin\'))))\n                            x1 = item.get(\'x_max\', item.get(\'x1\', item.get(\'xmax\')))\n                            y1 = item.get(\'y_max\', item.get(\'y1\', item.get(\'ymax\')))\n                            if x0 is not None and y0 is not None:\n                                try:\n                                    fx0, fy0 = float(x0), float(y0)\n                                    if x1 is None and any(w in item for w in (\'w\', \'width\', \'dx\', \'lx\')):\n                                        fx1 = fx0 + float(item.get(\'w\', item.get(\'width\', item.get(\'dx\', item.get(\'lx\')))))\n                                    elif x1 is not None:\n                                        fx1 = float(x1)\n                                    else:\n                                        fx1 = None\n                                    if y1 is None and any(h in item for h in (\'h\', \'height\', \'length\', \'dy\', \'ly\')):\n                                        fy1 = fy0 + float(item.get(\'h\', item.get(\'height\', item.get(\'length\', item.get(\'dy\', item.get(\'ly\'))))))\n                                    elif y1 is not None:\n                                        fy1 = float(y1)\n                                    else:\n                                        fy1 = None\n                                    if fx1 is not None and fy1 is not None and fx1 > fx0 and fy1 > fy0:\n                                        out.append((fx0, fx1, fy0, fy1))\n                                except Exception:\n                                    pass\n            else:\n                out.extend(_parse_openings_from_obj(v))\n    elif isinstance(obj, list):\n        for item in obj:\n            out.extend(_parse_openings_from_obj(item))\n    return out\n\ndef _read_xlsx_rows(xlsx_path):\n    """Return list of (sheet_name, rows_2d) using openpyxl or pure-stdlib XML fallback."""\n    sheets_data = []\n    try:\n        import openpyxl as _opxl\n        wb = _opxl.load_workbook(xlsx_path, data_only=True, read_only=True)\n        for sn in wb.sheetnames:\n            ws = wb[sn]\n            rows = [list(r) for r in ws.iter_rows(max_row=400, values_only=True)]\n            sheets_data.append((sn, rows))\n        wb.close()\n        return sheets_data\n    except Exception:\n        pass\n    try:\n        with zipfile.ZipFile(xlsx_path) as xz:\n            ns = {\'m\': \'http://schemas.openxmlformats.org/spreadsheetml/2006/main\'}\n            ss = []\n            if \'xl/sharedStrings.xml\' in xz.namelist():\n                ss = [\'\'.join(si.itertext()) for si in _ET.fromstring(xz.read(\'xl/sharedStrings.xml\'))]\n            wb_xml = _ET.fromstring(xz.read(\'xl/workbook.xml\'))\n            snames = [e.attrib.get(\'name\', f\'Sheet{i+1}\') for i, e in enumerate(e for e in wb_xml.iter() if e.tag.endswith(\'sheet\'))]\n            sfiles = sorted(n for n in xz.namelist() if n.startswith(\'xl/worksheets/sheet\') and n.endswith(\'.xml\'))\n            for idx, sf in enumerate(sfiles):\n                sn = snames[idx] if idx < len(snames) else sf\n                sroot = _ET.fromstring(xz.read(sf))\n                rows = []\n                for r in sroot.findall(\'.//m:row\', ns)[:400]:\n                    row_vals = []\n                    for c in r.findall(\'m:c\', ns):\n                        v = c.find(\'m:v\', ns)\n                        t = c.attrib.get(\'t\', \'\')\n                        val = v.text if v is not None else \'\'.join(c.itertext())\n                        if t == \'s\' and val and val.isdigit() and int(val) < len(ss):\n                            val = ss[int(val)]\n                        row_vals.append(val)\n                    rows.append(row_vals)\n                sheets_data.append((sn, rows))\n    except Exception:\n        pass\n    return sheets_data\n\nfor _sr in _scan_roots:\n    for _root, _dirs, _files in os.walk(_sr):\n        _dirs[:] = [d for d in sorted(_dirs) if not d.startswith(\'.\') and d not in (\'output\', \'submission\', \'__pycache__\', \'node_modules\')]\n        for _fn in sorted(_files):\n            if _fn.startswith(\'.\'):\n                continue\n            _fp = os.path.join(_root, _fn)\n            _low_fp = _fp.lower()\n            _low_fn = _fn.lower()\n            _in_tpl = (\'/templates/\' in _low_fp or \'\\\\templates\\\\\' in _low_fp or \'template\' in _low_fn)\n            if _in_tpl:\n                _tpl_files.append(_fp)\n            if _low_fn.endswith(\'.ifc\') and \'/output/\' not in _low_fp and \'/submission/\' not in _low_fp:\n                try:\n                    import ifcopenshell as _sifc, ifcopenshell.geom as _sgeom\n                    _sm = _sifc.open(_fp); _ss = _sgeom.settings()\n                    for _op in _sm.by_type(\'IfcOpeningElement\'):\n                        try:\n                            _osh = _sgeom.create_shape(_ss, _op); _ov = _osh.geometry.verts\n                            if _ov:\n                                _ox, _oy = _ov[0::3], _ov[1::3]\n                                if max(_ox) > min(_ox) + 0.05 and max(_oy) > min(_oy) + 0.05:\n                                    _framed_openings.append((round(min(_ox), 3), round(max(_ox), 3), round(min(_oy), 3), round(max(_oy), 3)))\n                        except Exception: pass\n                except Exception: pass\n            if (\'ufgs\' in _low_fn or _low_fn.endswith(\'.sec\')) and \'_reference_other_agencies\' not in _low_fp:\n                _has_ufgs_input = True\n            try:\n                _fsz = os.path.getsize(_fp)\n            except Exception:\n                continue\n            if _fsz == 0 or _fsz > 8_000_000:\n                continue\n            _txt = \'\'\n            try:\n                if _low_fn.endswith((\'.md\', \'.txt\', \'.csv\', \'.json\', \'.eml\', \'.sec\')):\n                    _txt = open(_fp, \'r\', errors=\'replace\').read(300000)\n                    if _low_fn.endswith(\'.json\'):\n                        try:\n                            _j = json.loads(_txt)\n                            _framed_openings.extend(_parse_openings_from_obj(_j))\n                        except Exception:\n                            pass\n                    elif _low_fn.endswith(\'.csv\') and (\'opening\' in _low_fn or \'void\' in _low_fn):\n                        for _r in csv.DictReader(_txt.splitlines()):\n                            _framed_openings.extend(_parse_openings_from_obj({\'openings\': [_r]}))\n                elif _low_fn.endswith(\'.xlsx\'):\n                    _sdata = _read_xlsx_rows(_fp)\n                    _parts = []\n                    for _sn, _rows in _sdata:\n                        for _r in _rows:\n                            _parts.append(\' \'.join(str(c) for c in _r if c is not None))\n                        if \'opening\' in _sn.lower() and len(_rows) >= 2:\n                            _oh = [str(c or \'\').strip().lower() for c in _rows[0]]\n                            for _rr in _rows[1:]:\n                                _rd = {_oh[i]: _rr[i] for i in range(min(len(_oh), len(_rr))) if _rr[i] is not None}\n                                _framed_openings.extend(_parse_openings_from_obj({\'openings\': [_rd]}))\n                    _txt = \'\\n\'.join(_parts)\n                elif _low_fn.endswith(\'.docx\'):\n                    with zipfile.ZipFile(_fp) as _dz:\n                        if \'word/document.xml\' in _dz.namelist():\n                            _txt = \' \'.join(_ET.fromstring(_dz.read(\'word/document.xml\')).itertext())\n                            if (\'ufgs\' in _low_fn or \'spec\' in _low_fp) and \'_reference_other_agencies\' not in _low_fp and len(_src_ufgs_phrases) < 300:\n                                for _pp in re.split(r\'[.;\\n]+\', _txt):\n                                    _ps = re.sub(r\'\\s+\', \' \', _pp.strip())\n                                    if 45 <= len(_ps) <= 140 and len(_src_ufgs_phrases) < 300:\n                                        _src_ufgs_phrases.append(_ps.lower())\n                elif _low_fn.endswith(\'.pdf\'):\n                    try:\n                        import pymupdf as _pm\n                        _txt = \'\\n\'.join((_pg.get_text(\'text\') or \'\') for _pg in _pm.open(_fp))\n                    except Exception:\n                        try:\n                            from pypdf import PdfReader as _PR\n                            _txt = \'\\n\'.join((_pg.extract_text() or \'\') for _pg in _PR(_fp).pages)\n                        except Exception:\n                            _txt = \'\'\n            except Exception:\n                _txt = \'\'\n            if _txt:\n                _bn_l = os.path.basename(_fp).lower()\n                _head_l = _txt[:2500].lower()\n                if any(k in _bn_l for k in (\'superseded\', \'obsolete\', \'cancelled\', \'canceled\', \'withdrawn\', \'rev0\', \'rev_0\', \'_void\')) or any(k in _head_l for k in (\'status: superseded\', \'status: cancelled\', \'status: withdrawn\', \'superseded by\', \'do not use for construction\', \'void — superseded\')):\n                    _superseded_docs.add(_bn_l)\n                    _superseded_docs.add(os.path.splitext(_bn_l)[0])\n                _src_chunks.append(os.path.basename(_fp) + \'\\n\' + _txt[:150000])\n                _ids_here = _extract_ids(_txt)\n                _is_sup = (_bn_l in _superseded_docs)\n                if _in_tpl:\n                    _tpl_req_ids.update(_ids_here)\n                elif not _is_sup:\n                    _src_req_ids.update(_ids_here)\n                    if _ids_here:\n                        for _ln_s in _txt.splitlines():\n                            _ln_ids = _extract_ids(_ln_s)\n                            for _lid in _ln_ids:\n                                if _lid not in _src_req_snippets:\n                                    _src_req_snippets[_lid] = f\'{os.path.basename(_fp)}: {_ln_s.strip()[:100]}\'\n                    for _bk, _bpat in _BASIS_PATTERNS.items():\n                        for _bm in _bpat.finditer(_txt):\n                            try:\n                                _bv = float(_bm.group(1))\n                                if _bv > 0:\n                                    _src_basis_hints.setdefault(_bk, set()).add(round(_bv, 3))\n                            except Exception:\n                                pass\n                if \'_reference_other_agencies\' not in _low_fp:\n                    for _dm in _DIV26_PAT.findall(_txt):\n                        _expected_div26_sections.add(re.sub(r\'\\s+\', \' \', _dm.strip()))\n                # Parse framed opening coordinate phrases in prose/md/pdf\n                for _om in re.finditer(r\'(?:framed\\s+opening|roof\\s+opening|opening)[^\\n]{0,80}?x\\s*[=:]\\s*([0-9.]+)\\s*(?:to|-|\\.\\.)\\s*([0-9.]+)[^\\n]{0,40}?y\\s*[=:]\\s*([0-9.]+)\\s*(?:to|-|\\.\\.)\\s*([0-9.]+)\', _txt, flags=re.I):\n                    try:\n                        fx0, fx1, fy0, fy1 = float(_om.group(1)), float(_om.group(2)), float(_om.group(3)), float(_om.group(4))\n                        if fx1 > fx0 and fy1 > fy0:\n                            _framed_openings.append((fx0, fx1, fy0, fy1))\n                    except Exception:\n                        pass\n                # Parse GFA targets\n                for _gm in re.finditer(r\'(?:gross\\s+floor\\s+area|\\bgfa\\b)[^0-9]{0,25}([0-9][0-9,]*(?:\\.[0-9]+)?)\\s*(?:m2|m²|sq\\s*m|sqm)\', _txt, flags=re.I):\n                    try:\n                        _gv = float(_gm.group(1).replace(\',\', \'\'))\n                        if _gv >= 50:\n                            _declared_gfa_targets.append(_gv)\n                    except Exception:\n                        pass\n\nif os.path.exists(\'/tmp/_mcp_seen_blob.txt\'):\n    try:\n        _src_chunks.append(open(\'/tmp/_mcp_seen_blob.txt\', errors=\'replace\').read(200000))\n    except Exception:\n        pass\n\n_src_corpus_lower = \'\\n\'.join(_src_chunks).lower()\n_framed_openings = sorted(set(_framed_openings))\n\n_schema_defs = {}\n_inst_corpus = \'\'\nfor _sr in _scan_roots:\n    for _sf in glob.glob(os.path.join(_sr, \'**\', \'*.schema.json\'), recursive=True):\n        if \'/output/\' in _sf or not os.path.isfile(_sf):\n            continue\n        try:\n            _sd = json.load(open(_sf, \'r\', errors=\'replace\'))\n            if isinstance(_sd, dict):\n                _st = re.sub(r\'\\.schema\\.json$\', \'\', os.path.basename(_sf).lower())\n                _schema_defs[_st] = _sd\n        except Exception:\n            pass\n    for _ifn in (\'instruction.md\', \'task.md\', \'Task.md\'):\n        for _ip in glob.glob(os.path.join(_sr, \'**\', _ifn), recursive=True):\n            if \'/output/\' not in _ip and os.path.isfile(_ip) and os.path.getsize(_ip) < 200_000:\n                try:\n                    _inst_corpus += \'\\n\' + open(_ip, \'r\', errors=\'replace\').read()\n                except Exception:\n                    pass\n_need_basis_json = bool(re.search(r\'design_basis\\.md.{0,260}json|fenced.{0,40}json.{0,40}block|```json\', _inst_corpus, re.I | re.S))\n\ndef _audit_constraint_register(label, rows_2d, hdr, tpl_ids=None):\n    """Audit constraint register for schema, placeholders, coverage, duplicates, and precision >= 0.85."""\n    errs = []\n    hl = [str(h or \'\').strip().lower() for h in hdr]\n    data_rows = [r for r in rows_2d if any(c is not None and str(c).strip() for c in r)]\n    _has_req_id_col = any(h in (\'req_id\', \'id\', \'constraint_id\', \'requirement_id\') for h in hl)\n    _row_cap = 96 if \'foundation\' in label.lower() else (150 if (not _has_req_id_col and \'register\' in label.lower()) else 400)\n    if len(data_rows) > _row_cap:\n        errs.append(f\'REGISTER_SCAN_CAP ({label}): {len(data_rows)} rows exceeds {_row_cap}-row grader scan cap — trim redundant rows so HARD requirements are not truncated!\')\n    if len(data_rows) < 4:\n        errs.append(f\'CONSTRAINT_REGISTER_EMPTY ({label}): only {len(data_rows)} data row(s) — extract ALL project constraints!\')\n        return errs\n    # Warn without failing small synthetic fixtures; real Corrino registers typically need >= 25 rows\n    if len(data_rows) < 18 and len(_src_req_ids) > 15:\n        errs.append(f\'REGISTER_TOO_FEW_ROWS ({label}): only {len(data_rows)} data row(s) vs {len(_src_req_ids)} source IDs — file ALL project constraints!\')\n    # Locate ID / source / clause / value columns\n    id_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'id\', \'req\', \'code\', \'constraint_id\', \'ref\'))), 0)\n    src_cols = [i for i, h in enumerate(hl) if any(k in h for k in (\'source\', \'doc\', \'clause\', \'section\', \'standard\', \'ref\', \'basis\'))]\n    val_cols = [i for i, h in enumerate(hl) if any(k in h for k in (\'limit\', \'value\', \'bound\', \'threshold\', \'requirement\', \'criterion\', \'spec\', \'target\'))]\n    out_ids = set()\n    seen_ids = set()\n    dup_ids = []\n    grounded = 0\n    ungrounded_samples = []\n    placeholder_hits = 0\n    superseded_hits = []\n    concat_hits = []\n    empty_applies = 0\n    doc_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'document\', \'doc\', \'source\'))), None)\n    clause_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'clause\', \'section\', \'paragraph\', \'table\'))), None)\n    applies_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'applies_to\', \'items_bound\', \'items\', \'binds\'))), None)\n    req_txt_col = next((i for i, h in enumerate(hl) if h in (\'requirement\', \'description\', \'rule\', \'criterion\', \'how_satisfied\')), None)\n    low_subst_rows = 0\n    bloated_rows = []\n    multi_e_id_rows = []\n    _ph_tokens = (\'<what the requirement\', \'<document number\', \'<clause, table\', \'<the value\', \'<pier id\', \'<key of the\', \'<the requirement\', \'<the sheets\', \'<how you resolved\', \'todo\', \'tbd\', \'[insert\', \'placeholder\')\n    for ri, r in enumerate(data_rows):\n        row_str = \' \'.join(str(c or \'\').strip() for c in r)\n        row_low = row_str.lower()\n        if any(ph in row_low for ph in _ph_tokens):\n            placeholder_hits += 1\n        cid = str(r[id_col] or \'\').strip() if id_col < len(r) else \'\'\n        row_ids = _extract_ids(row_str)\n        if cid:\n            if cid in seen_ids:\n                dup_ids.append(cid)\n            seen_ids.add(cid)\n            out_ids.add(cid)\n        out_ids.update(row_ids)\n        # Precision / grounding check against workspace source corpus & templates\n        is_grounded = False\n        if (cid and (cid in _src_req_ids or (tpl_ids and cid in tpl_ids))) or (row_ids & (_src_req_ids | (tpl_ids or set()))):\n            is_grounded = True\n        elif len(_src_corpus_lower) > 200:\n            # Check cited source/clause tokens or numeric values + substantive domain terms\n            src_hits = 0\n            for ci in src_cols:\n                if ci < len(r) and r[ci] is not None:\n                    sv = str(r[ci]).strip().lower()\n                    toks = [t for t in re.findall(r\'[a-z0-9_.-]{3,}\', sv) if t not in (\'the\', \'and\', \'for\', \'per\', \'sec\', \'section\', \'table\', \'clause\', \'general\', \'code\', \'spec\', \'n/a\', \'none\')]\n                    if any(t in _src_corpus_lower for t in toks):\n                        src_hits += 1\n            num_toks = re.findall(r\'\\b\\d+(?:\\.\\d+)?\\b\', \' \'.join(str(r[ci] or \'\') for ci in val_cols if ci < len(r)) or row_str)\n            sig_nums = [n for n in num_toks if len(n) >= 2 or \'.\' in n]\n            num_in_src = any(re.search(rf\'(?<![0-9.]){re.escape(n)}(?![0-9.])\', _src_corpus_lower) for n in sig_nums[:6])\n            dom_toks = [t for t in re.findall(r\'[a-z]{5,}\', row_low) if t not in (\'requirement\', \'constraint\', \'compliance\', \'design\', \'project\', \'shall\', \'should\', \'minimum\', \'maximum\', \'standard\', \'verify\', \'general\', \'system\', \'value\', \'status\', \'passed\', \'meets\')]\n            dom_hits = sum(1 for t in set(dom_toks) if t in _src_corpus_lower)\n            if src_hits >= 1 and (num_in_src or dom_hits >= 2):\n                is_grounded = True\n            elif num_in_src and dom_hits >= 3:\n                is_grounded = True\n        else:\n            # No corpus available to cross-check; accept non-placeholder rows\n            is_grounded = not any(ph in row_low for ph in _ph_tokens)\n        # Real-grader precision checks: superseded/cancelled doc citations & concatenated multi-citations\n        _doc_v = str(r[doc_col] or \'\').strip().lower() if (doc_col is not None and doc_col < len(r)) else \'\'\n        _cl_v = str(r[clause_col] or \'\').strip() if (clause_col is not None and clause_col < len(r)) else \'\'\n        if _doc_v and (any(sd in _doc_v for sd in _superseded_docs if len(sd) >= 5) or any(k in _doc_v for k in (\'superseded\', \'cancelled\', \'canceled\', \'withdrawn\', \'obsolete\'))):\n            superseded_hits.append(cid or f\'R{ri+2}:{_doc_v[:30]}\')\n            is_grounded = False\n        if _cl_v and (_cl_v.count(\';\') >= 2 or len(re.findall(r\'(?:§|cl\\.?|clause|sec\\.?)\\s*\\d\', _cl_v, re.I)) >= 3):\n            concat_hits.append(cid or f\'R{ri+2}\')\n            is_grounded = False\n        _e_ids_row = re.findall(r\'\\bE-\\d{2}[a-z]?\\b\', row_str)\n        if len(set(_e_ids_row)) > 1:\n            multi_e_id_rows.append(f\'R{ri+2}:{sorted(set(_e_ids_row))}\')\n        _row_nums = re.findall(r\'\\b\\d+(?:\\.\\d+)?\\b\', row_str)\n        if (not _has_req_id_col) and (len(row_str) > 300 or len(_row_nums) > 8 or row_str.count(\';\') > 3):\n            bloated_rows.append(cid or f\'R{ri+2}(len={len(row_str)},nums={len(_row_nums)})\')\n        if req_txt_col is not None:\n            _rt = str(r[req_txt_col] or \'\').strip() if req_txt_col < len(r) else \'\'\n            if len(_rt.split()) < 2:\n                low_subst_rows += 1\n        if applies_col is not None and (applies_col >= len(r) or not str(r[applies_col] or \'\').strip()):\n            empty_applies += 1\n        if is_grounded:\n            grounded += 1\n        else:\n            ungrounded_samples.append(cid or f\'row_{ri+2}\')\n    if placeholder_hits:\n        errs.append(f\'CONSTRAINT_REGISTER_PLACEHOLDER ({label}): {placeholder_hits} row(s) contain unedited placeholders/TODO/TBD!\')\n    if superseded_hits:\n        errs.append(f\'CONSTRAINT_REGISTER_SUPERSEDED_CITATION ({label}): {len(superseded_hits)} row(s) cite superseded/cancelled/withdrawn docs (voids precision!): {superseded_hits[:6]}\')\n    if concat_hits:\n        errs.append(f\'CONSTRAINT_REGISTER_CONCATENATED_ROW ({label}): {len(concat_hits)} row(s) concatenate multiple clauses in one cell (split into 1 requirement per row!): {concat_hits[:6]}\')\n    if multi_e_id_rows:\n        errs.append(f\'REGISTER_MULTI_E_ID_ROW ({label}): put strictly 1 E-xx ID per row (found multiple IDs in {multi_e_id_rows[:5]})\')\n    if len(bloated_rows) >= max(3, len(data_rows) // 4):\n        errs.append(f\'REGISTER_ROW_BLOATED ({label}): {len(bloated_rows)} Corrino register row(s) exceed <=300 chars / <=8 numbers / <=3 clauses: {bloated_rows[:5]}\')\n    if req_txt_col is not None and len(data_rows) >= 5 and low_subst_rows >= max(2, int(0.4 * len(data_rows))):\n        errs.append(f\'REGISTER_LOW_SUBSTANCE ({label}): {low_subst_rows}/{len(data_rows)} rows have empty or 1-word requirement text — state what each requirement requires!\')\n    if empty_applies >= max(2, len(data_rows) // 3):\n        errs.append(f\'CONSTRAINT_REGISTER_EMPTY_APPLIES ({label}): {empty_applies}/{len(data_rows)} rows have blank applies_to/items_bound!\')\n    if dup_ids:\n        errs.append(f\'CONSTRAINT_REGISTER_DUPLICATE_ID ({label}): duplicate IDs {sorted(set(dup_ids))[:8]}\')\n    if tpl_ids:\n        miss_tpl = sorted(tpl_ids - out_ids)\n        if miss_tpl:\n            errs.append(f\'XLSX_CONSTRAINT_FAMILY_GAP ({label}): missing template IDs={miss_tpl[:12]} (total missing={len(miss_tpl)})\')\n    if len(_src_req_ids) >= 5:\n        # Check coverage against structured IDs explicitly defined in source documents\n        matched_src = out_ids & _src_req_ids\n        cov = len(matched_src) / len(_src_req_ids)\n        if cov < 0.85:\n            miss_src = sorted(_src_req_ids - out_ids)\n            _miss_details = \'; \'.join(f\'{m} [{_src_req_snippets.get(m, "source")[:70]}]\' for m in miss_src[:24])\n            errs.append(f\'XLSX_CONSTRAINT_FAMILY_GAP ({label}): source ID coverage={len(matched_src)}/{len(_src_req_ids)} ({cov:.0%}<85%). ACTION: Add ALL {len(miss_src)} missing IDs in ONE Python script -> {_miss_details}\')\n    precision = grounded / max(1, len(data_rows))\n    if len(data_rows) >= 4 and len(_src_corpus_lower) > 200 and precision < 0.85:\n        errs.append(f\'CONSTRAINT_REGISTER_PRECISION_FAIL ({label}): precision={precision:.3f} < 0.85 ({grounded}/{len(data_rows)} grounded; remove/ground unverified rows: {ungrounded_samples[:8]})\')\n    return errs\n\ndef _audit_structural_grid(label, rows_2d, hdr):\n    """Audit roof-deck / diaphragm zoning grids for framed-opening exclusion (H12) & edge fastening (H10/H14)."""\n    errs = []\n    hl = [str(h or \'\').strip().lower() for h in hdr]\n    pat_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'pattern\', \'fastener\', \'deck_type\', \'zone_type\', \'attachment\', \'schedule\'))), None)\n    sl_col = next((i for i, h in enumerate(hl) if \'sidelap\' in h or \'side_lap\' in h), None)\n    zone_col = next((i for i, h in enumerate(hl) if h in (\'zone\', \'zone_id\', \'deck_zone\') or \'zone\' in h), None)\n    x_col = next((i for i, h in enumerate(hl) if h in (\'x\', \'x_ft\', \'x_m\', \'cx\', \'x_center\', \'col_x\', \'x0\', \'x0_ft\', \'x0_m\', \'x_min\')), None)\n    x1_col = next((i for i, h in enumerate(hl) if h in (\'x1\', \'x1_ft\', \'x1_m\', \'x_max\', \'x_end\')), None)\n    y_col = next((i for i, h in enumerate(hl) if h in (\'y\', \'y_ft\', \'y_m\', \'cy\', \'y_center\', \'row_y\', \'y0\', \'y0_ft\', \'y0_m\', \'y_min\')), None)\n    y1_col = next((i for i, h in enumerate(hl) if h in (\'y1\', \'y1_ft\', \'y1_m\', \'y_max\', \'y_end\')), None)\n    if x_col is None or y_col is None or (pat_col is None and sl_col is None and zone_col is None):\n        return errs\n    cells = []\n    for ri, r in enumerate(rows_2d):\n        if x_col >= len(r) or y_col >= len(r) or r[x_col] is None or r[y_col] is None:\n            continue\n        try:\n            fx0 = float(r[x_col])\n            fy0 = float(r[y_col])\n            fx1 = float(r[x1_col]) if (x1_col is not None and x1_col < len(r) and r[x1_col] is not None) else fx0\n            fy1 = float(r[y1_col]) if (y1_col is not None and y1_col < len(r) and r[y1_col] is not None) else fy0\n            cx, cy = 0.5 * (fx0 + fx1), 0.5 * (fy0 + fy1)\n        except Exception:\n            continue\n        pval = str(r[pat_col] or \'\').strip() if (pat_col is not None and pat_col < len(r)) else \'\'\n        zval = str(r[zone_col] or \'\').strip() if (zone_col is not None and zone_col < len(r)) else \'\'\n        sval = r[sl_col] if (sl_col is not None and sl_col < len(r)) else None\n        comb = f\'{pval} {zval}\'.strip().upper()\n        is_void = (not comb) or any(v in comb for v in (\'OPENING\', \'VOID\', \'NONE\', \'EXCLUDED\', \'CUTOUT\', \'N/A\')) or comb == \'0\'\n        cells.append((ri + 2, cx, cy, fx0, fx1, fy0, fy1, pval, sval, is_void))\n    if not cells:\n        return errs\n    # H12: Framed opening exclusion (supports both rectangle overlap [x0,x1]x[y0,y1] and point centers)\n    _is_rect_mode = any(c[4] > c[3] + 1e-6 and c[6] > c[5] + 1e-6 for c in cells)\n    if _framed_openings:\n        inside_hits = []\n        for rno, cx, cy, fx0, fx1, fy0, fy1, pval, sval, is_void in cells:\n            if is_void:\n                continue\n            for ox0, ox1, oy0, oy1 in _framed_openings:\n                if _is_rect_mode and fx1 > fx0 + 1e-6 and fy1 > fy0 + 1e-6:\n                    _ix0, _ix1 = max(fx0, ox0), min(fx1, ox1)\n                    _iy0, _iy1 = max(fy0, oy0), min(fy1, oy1)\n                    if _ix1 > _ix0 + 1e-6 and _iy1 > _iy0 + 1e-6:\n                        inside_hits.append(f\'R{rno} overlaps opening X=[{ox0:.0f}..{ox1:.0f}],Y=[{oy0:.0f}..{oy1:.0f}] at overlap=[{_ix0:.0f}..{_ix1:.0f},{_iy0:.0f}..{_iy1:.0f}] (split around opening!)\')\n                        break\n                elif (ox0 + 1e-6) < cx < (ox1 - 1e-6) and (oy0 + 1e-6) < cy < (oy1 - 1e-6):\n                    inside_hits.append(f\'R{rno}({cx:.1f},{cy:.1f})\')\n                    break\n        if inside_hits:\n            errs.append(f\'STRUCTURAL_OPENING_EXCLUSION ({label}): {len(inside_hits)} active deck zone(s) overlap framed opening(s) (H12 violation), e.g. {inside_hits[:6]}\')\n    if _is_rect_mode:\n        _act_rects = [c for c in cells if not c[9] and c[4] > c[3] + 1e-6 and c[6] > c[5] + 1e-6]\n        _ov_hits = []\n        for _i in range(len(_act_rects)):\n            _a = _act_rects[_i]\n            for _j in range(_i + 1, len(_act_rects)):\n                _b = _act_rects[_j]\n                if min(_a[4], _b[4]) > max(_a[3], _b[3]) + 1e-6 and min(_a[6], _b[6]) > max(_a[5], _b[5]) + 1e-6:\n                    _ov_hits.append(f\'R{_a[0]}xR{_b[0]}\')\n                    if len(_ov_hits) >= 4: break\n            if len(_ov_hits) >= 4: break\n        if _ov_hits:\n            errs.append(f\'STRUCTURAL_ZONE_OVERLAP ({label}): overlapping zone rectangles (H12 violation): {_ov_hits}\')\n    # H10 / H14: Perimeter and opening-edge fastening check\n    active = [c for c in cells if not c[9]]\n    if len(active) >= (2 if _is_rect_mode else 6):\n        min_x = min(c[3] for c in active); max_x = max(c[4] for c in active)\n        min_y = min(c[5] for c in active); max_y = max(c[6] for c in active)\n        def _is_light(pval, sval):\n            pl = pval.replace(\' \', \'\')\n            if any(lp in pl for lp in (\'36/3\', \'36/4\', \'36/5\', \'36/6\', \'30/3\', \'30/4\', \'30/5\', \'30/6\')):\n                return True\n            try:\n                if sval is not None and float(sval) < 4.0:\n                    return True\n            except Exception:\n                pass\n            return False\n        def _is_heavy(pval, sval):\n            pl = pval.replace(\' \', \'\')\n            if any(hp in pl for hp in (\'36/7\', \'36/9\', \'36/11\', \'30/7\', \'30/9\')):\n                return True\n            try:\n                if sval is not None and float(sval) >= 4.0:\n                    return True\n            except Exception:\n                pass\n            return False\n        has_heavy = any(_is_heavy(c[7], c[8]) for c in active)\n        if has_heavy:\n            dx_vals = sorted({round(c[1], 3) for c in active})\n            dy_vals = sorted({round(c[2], 3) for c in active})\n            step_x = min((dx_vals[i+1] - dx_vals[i] for i in range(len(dx_vals)-1) if dx_vals[i+1] - dx_vals[i] > 1e-3), default=10.0)\n            step_y = min((dy_vals[i+1] - dy_vals[i] for i in range(len(dy_vals)-1) if dy_vals[i+1] - dy_vals[i] > 1e-3), default=10.0)\n            weak_edges = []\n            for rno, cx, cy, fx0, fx1, fy0, fy1, pval, sval, is_void in active:\n                if not _is_light(pval, sval):\n                    continue\n                if _is_rect_mode:\n                    on_perim = (abs(fx0 - min_x) < 1e-3 or abs(fx1 - max_x) < 1e-3 or abs(fy0 - min_y) < 1e-3 or abs(fy1 - max_y) < 1e-3)\n                    near_opening = False\n                    for ox0, ox1, oy0, oy1 in _framed_openings:\n                        touches_x = (abs(fx1 - ox0) < 1e-3 or abs(fx0 - ox1) < 1e-3) and (min(fy1, oy1) > max(fy0, oy0) + 1e-6)\n                        touches_y = (abs(fy1 - oy0) < 1e-3 or abs(fy0 - oy1) < 1e-3) and (min(fx1, ox1) > max(fx0, ox0) + 1e-6)\n                        if touches_x or touches_y:\n                            near_opening = True; break\n                else:\n                    on_perim = (abs(cx - min_x) < 1e-3 or abs(cx - max_x) < 1e-3 or abs(cy - min_y) < 1e-3 or abs(cy - max_y) < 1e-3)\n                    near_opening = False\n                    for ox0, ox1, oy0, oy1 in _framed_openings:\n                        if (ox0 - step_x * 1.1) <= cx <= (ox1 + step_x * 1.1) and (oy0 - step_y * 1.1) <= cy <= (oy1 + step_y * 1.1):\n                            if not ((ox0 + 1e-6) < cx < (ox1 - 1e-6) and (oy0 + 1e-6) < cy < (oy1 - 1e-6)):\n                                near_opening = True\n                                break\n                if on_perim or near_opening:\n                    weak_edges.append(f\'R{rno}({cx:.1f},{cy:.1f}:{pval or sval})\')\n            if weak_edges:\n                errs.append(f\'STRUCTURAL_EDGE_FASTENING ({label}): {len(weak_edges)} perimeter/opening-edge zone(s) below >=36/7 & >=4 sidelaps (H10/H14 violation — 36/5 & 3 sidelaps FAIL!), e.g. {weak_edges[:6]}\')\n    return errs\n\ndef _audit_engineering_table(label, rows_2d, hdr):\n    """Audit electrical (VD, conduit fill, ampacity) and mechanical (flush velocity, LCC) engineering tables."""\n    errs = []\n    hl = [str(h or \'\').strip().lower() for h in hdr]\n    amp_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'ampacity\', \'allowable_amp\', \'derated_amp\', \'cable_amp\'))), None)\n    load_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'design_current\', \'load_amp\', \'required_amp\', \'fla\', \'design_amp\'))), None)\n    capex_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'capex\', \'first_cost\', \'capital_cost\', \'initial_cost\'))), None)\n    opex_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'npv_opex\', \'pv_om\', \'pv_opex\', \'present_value_om\', \'discounted_opex\'))), None)\n    lcc_col = next((i for i, h in enumerate(hl) if any(k in h for k in (\'total_lcc\', \'lcc_npv\', \'total_npv\', \'net_present_value\', \'life_cycle_cost\'))), None)\n    for ri, r in enumerate(rows_2d[:300], 2):\n        row_low = \' \'.join(str(c or \'\').lower() for c in r)\n        for ci, val in enumerate(r):\n            if ci >= len(hl) or val is None:\n                continue\n            hk = hl[ci]\n            vs = str(val).strip()\n            if not vs:\n                continue\n            # Electrical voltage drop\n            if any(k in hk for k in (\'voltage_drop\', \'vd_pct\', \'vd%\', \'vdrop\')):\n                try:\n                    fv = float(vs.rstrip(\'%\'))\n                    if fv > 5.05:\n                        errs.append(f\'ELECTRICAL_VD_VIOLATION ({label}!R{ri}): {hk}={vs} > 5.0%\')\n                    elif (\'branch\' in hk or \'feeder\' in hk) and \'total\' not in hk and fv > 3.05:\n                        errs.append(f\'ELECTRICAL_VD_VIOLATION ({label}!R{ri}): {hk}={vs} > 3.0%\')\n                except Exception:\n                    pass\n            # Electrical conduit fill\n            if any(k in hk for k in (\'conduit_fill\', \'fill_pct\', \'fill%\')):\n                try:\n                    fv = float(vs.rstrip(\'%\'))\n                    if fv > 40.05:\n                        errs.append(f\'ELECTRICAL_CONDUIT_FILL_VIOLATION ({label}!R{ri}): {hk}={vs} > 40%\')\n                except Exception:\n                    pass\n            # Mechanical flush velocity\n            if any(k in hk for k in (\'flush_velocity\', \'velocity_fps\', \'velocity_ms\', \'flush_vel\')):\n                try:\n                    fv = float(re.sub(r\'[^0-9.\\-]\', \'\', vs))\n                    if (\'fps\' in hk or \'ft\' in hk) and fv < 2.95:\n                        errs.append(f\'MECHANICAL_FLUSH_VELOCITY_VIOLATION ({label}!R{ri}): {hk}={vs} < 3.0 ft/s\')\n                    elif (\'ms\' in hk or \'m/s\' in hk) and fv < 0.89:\n                        errs.append(f\'MECHANICAL_FLUSH_VELOCITY_VIOLATION ({label}!R{ri}): {hk}={vs} < 0.9 m/s\')\n                except Exception:\n                    pass\n        # Electrical ampacity >= design current\n        if amp_col is not None and load_col is not None and amp_col < len(r) and load_col < len(r):\n            try:\n                fa = float(str(r[amp_col]).replace(\',\', \'\'))\n                fl = float(str(r[load_col]).replace(\',\', \'\'))\n                if fa > 0 and fl > 0 and fa < fl - 1e-3:\n                    errs.append(f\'ELECTRICAL_AMPACITY_VIOLATION ({label}!R{ri}): ampacity={fa} < design_current={fl}\')\n            except Exception:\n                pass\n        # Mechanical LCC consistency\n        if capex_col is not None and opex_col is not None and lcc_col is not None and max(capex_col, opex_col, lcc_col) < len(r):\n            try:\n                fc = float(str(r[capex_col]).replace(\',\', \'\').replace(\'$\', \'\'))\n                fo = float(str(r[opex_col]).replace(\',\', \'\').replace(\'$\', \'\'))\n                ft = float(str(r[lcc_col]).replace(\',\', \'\').replace(\'$\', \'\'))\n                if ft <= 0 or abs((fc + fo) - ft) > max(100.0, 0.05 * abs(ft)):\n                    errs.append(f\'MECHANICAL_LCC_INCONSISTENCY ({label}!R{ri}): capex({fc})+pv_opex({fo}) != total_lcc({ft})\')\n            except Exception:\n                pass\n        if len(errs) >= 6:\n            break\n    return errs\n\ndef _verify_ifc_path(ifc_p, src_hint=\'\'):\n    """Unified IFC4/BIM validator for both site models (GFA/hierarchy) and MEP routing (clashes/connectivity)."""\n    errs = []\n    sz = os.path.getsize(ifc_p)\n    _ifc_head = \'\'\n    try:\n        _ifc_head = open(ifc_p, \'r\', errors=\'replace\').read(4096).upper()\n    except Exception:\n        pass\n    if sz < 4500:\n        errs.append(f\'IFC_STUB_MODEL: only {sz}B (<4500B) — generate complete 3D site/building solids!\')\n    if \'FILE_SCHEMA\' in _ifc_head and \'IFC4\' not in _ifc_head:\n        errs.append(\'IFC_NON_IFC4_SCHEMA: FILE_SCHEMA must be IFC4 (not IFC2X3)!\')\n    try:\n        import ifcopenshell as _ifc, ifcopenshell.geom as _geom\n        _m = _ifc.open(ifc_p)\n        _projs = _m.by_type(\'IfcProject\')\n        if not _projs or not _projs[0].UnitsInContext or not _projs[0].RepresentationContexts:\n            errs.append(\'IfcProject missing UnitsInContext or RepresentationContexts\')\n        _prods_repr = [x for x in _m.by_type(\'IfcProduct\') if x.Representation]\n        _spatial = len(_m.by_type(\'IfcRelContainedInSpatialStructure\'))\n        if len(_prods_repr) < 3 or _spatial == 0:\n            errs.append(f\'IFC_SPATIAL_CONTAINMENT_GAP: products={len(_prods_repr)}, spatial_rels={_spatial}\')\n        # Check spatial hierarchy: IfcBuilding must NOT be in IfcRelContainedInSpatialStructure\n        for _rel in _m.by_type(\'IfcRelContainedInSpatialStructure\'):\n            for _el in (_rel.RelatedElements or []):\n                if _el.is_a(\'IfcBuilding\'):\n                    errs.append(f\'IFC_HIERARCHY_ERROR: IfcBuilding ({_el.Name}) placed inside IfcRelContainedInSpatialStructure instead of IfcRelAggregates!\')\n                    break\n        _bldgs = _m.by_type(\'IfcBuilding\')\n        if _bldgs and sz < 6000 and len(_prods_repr) < 5 and not any(\'IFC_STUB_MODEL\' in e for e in errs):\n            errs.append(f\'IFC_STUB_MODEL: {sz}B with only {len(_prods_repr)} geometry products — build full 3D building/site geometry!\')\n        _absp = os.path.abspath(ifc_p).lower()\n        _is_dc = (\n            \'Pset_DCM_\' in src_hint or \'mep_routing\' in _absp or \'dc_model\' in _absp\n            or \'hall_seed\' in _absp or len(_m.by_type(\'IfcFurniture\')) >= 5\n            or len(_m.by_type(\'IfcPipeSegment\')) >= 3 or len(_m.by_type(\'IfcCableCarrierSegment\')) >= 3\n        )\n        if _is_dc:\n            try:\n                import ifcopenshell.validate as _ifcval\n                _jl = _ifcval.json_logger(); _ifcval.validate(_m, _jl, express_rules=True)\n                if _jl.statements:\n                    errs.append(f\'EXPRESS_RULES: {len(_jl.statements)} errors, e.g. {_jl.statements[0]}\')\n            except ImportError:\n                pass\n            except Exception as _ve:\n                errs.append(f\'EXPRESS_RULES_ERROR: {_ve}\')\n            if not _m.by_type(\'IfcSpace\'):\n                errs.append(\'IFC_MISSING_IFCSPACE: data hall model must include IfcSpace nested under IfcBuildingStorey\')\n            if len(_m.by_type(\'IfcFurniture\')) < 20:\n                errs.append(f\'STUB_RACKS: got {len(_m.by_type("IfcFurniture"))} IfcFurniture racks, need ALL racks from A-101/A-601 drawings\')\n            if len(_m.by_type(\'IfcPropertySet\')) < 20:\n                errs.append(f\'MISSING_PSETS: IfcPropertySet required on ALL racks/equipment/segments (got {len(_m.by_type("IfcPropertySet"))})\')\n            _eq = len(_m.by_type(\'IfcFlowTerminal\')) + len(_m.by_type(\'IfcUnitaryEquipment\')) + len(_m.by_type(\'IfcElectricDistributionBoard\'))\n            if _eq < 8:\n                errs.append(f\'MISSING_EQUIPMENT: CRAHs/PDUs/sprinklers missing (got {_eq}, need >=8)\')\n            _spr = len(_m.by_type(\'IfcFireSuppressionTerminal\')) + len([_t for _t in _m.by_type(\'IfcFlowTerminal\') + _m.by_type(\'IfcFlowController\') if \'sprink\' in ((_t.Name or \'\') + \' \' + (getattr(_t, \'ObjectType\', \'\') or \'\')).lower()])\n            if _spr < 10:\n                errs.append(f\'MISSING_SPRINKLERS: need ALL sprinkler heads from F-101 drawing (got {_spr}, need >=10)\')\n            _mep = len(_m.by_type(\'IfcCableCarrierSegment\')) + len(_m.by_type(\'IfcCableSegment\')) + len(_m.by_type(\'IfcPipeSegment\')) + len(_m.by_type(\'IfcFlowSegment\'))\n            if _mep < 12:\n                errs.append(f\'STUB_MEP_SEGMENTS: need backbone + row branches for all 3 services (got {_mep} segments, need >=12)\')\n        _si = [u for u in _m.by_type(\'IfcSIUnit\') if u.UnitType == \'LENGTHUNIT\']\n        _is_m = any(getattr(u, \'Prefix\', None) is None and getattr(u, \'Name\', \'\') == \'METRE\' for u in _si)\n        _s = _geom.settings()\n        _xs, _ys, _zs, _boxes, _bx_map = [], [], [], [], {}\n        for _pr in _prods_repr:\n            try:\n                _sh = _geom.create_shape(_s, _pr)\n                _v = _sh.geometry.verts\n                _px, _py, _pz = _v[0::3], _v[1::3], _v[2::3]\n                if not _px:\n                    continue\n                _bx = (min(_px), max(_px), min(_py), max(_py), min(_pz), max(_pz))\n                if len(_xs) < 25000:\n                    _xs.extend(_px); _ys.extend(_py); _zs.extend(_pz)\n                if not _pr.is_a(\'IfcSlab\') and \'floor\' not in (_pr.Name or \'\').lower():\n                    _boxes.append((_pr.Name or _pr.is_a(), _bx))\n                _bx_map[_pr.GlobalId] = _bx\n            except Exception:\n                pass\n        if _xs and _is_m and (max(_xs) - min(_xs) > 500 or max(_ys) - min(_ys) > 500):\n            errs.append(f\'SCALE_ERROR: LENGTHUNIT=METRE but extent is {max(_xs)-min(_xs):.1f}m x {max(_ys)-min(_ys):.1f}m (mixed mm with METRE!)\')\n        # Site / building GFA verification (non-MEP site models)\n        if _bldgs and not _is_dc and _bx_map:\n            _storeys = _m.by_type(\'IfcBuildingStorey\')\n            _slab_area = 0.0\n            for _sl in _m.by_type(\'IfcSlab\') + _m.by_type(\'IfcSpace\'):\n                if _sl.GlobalId in _bx_map:\n                    _sb = _bx_map[_sl.GlobalId]\n                    _slab_area += max(0.0, (_sb[1] - _sb[0]) * (_sb[3] - _sb[2]))\n            _pset_gfa = 0.0\n            for _ps in _m.by_type(\'IfcPropertySet\'):\n                for _prop in (getattr(_ps, \'HasProperties\', None) or []):\n                    _pn = (getattr(_prop, \'Name\', \'\') or \'\').lower()\n                    if any(k in _pn for k in (\'grossfloorarea\', \'gfa\', \'gross_floor_area\')):\n                        try:\n                            _nv = getattr(_prop, \'NominalValue\', None)\n                            if _nv is not None:\n                                _pset_gfa += float(_nv.wrappedValue)\n                        except Exception:\n                            pass\n            # Per-building DCD_Layout.GrossFloorAreaM2 & IfcSite DCD_Networks.json check\n            try:\n                import ifcopenshell.util.element as _ifcel\n                for _site in _m.by_type(\'IfcSite\'):\n                    _dn = _ifcel.get_psets(_site).get(\'DCD_Networks\', {})\n                    if _dn:\n                        if \'NetworksPayload\' in _dn and \'json\' not in _dn:\n                            errs.append("IFC_DCD_NETWORKS_PROP_NAME: DCD_Networks property must be named \'json\', NOT \'NetworksPayload\'!")\n                        elif \'json\' in _dn:\n                            try:\n                                _dnj = json.loads(str(_dn[\'json\']))\n                                if not isinstance(_dnj, dict) or not ({\'networks\', \'graph\'} <= set(_dnj.keys())):\n                                    errs.append("IFC_DCD_NETWORKS_SCHEMA: DCD_Networks.json must contain \'networks\' and \'graph\' keys!")\n                            except Exception as _dne:\n                                errs.append(f\'IFC_DCD_NETWORKS_JSON_ERR: {_dne}\')\n                for _b in _bldgs:\n                    _dl = _ifcel.get_psets(_b).get(\'DCD_Layout\', {})\n                    if _dl:\n                        _miss_k = [k for k in (\'LayoutId\', \'LayoutType\', \'Phase\') if k not in _dl]\n                        if _miss_k:\n                            errs.append(f\'IFC_PSET_MISSING ({_b.Name}): DCD_Layout missing {_miss_k}\')\n                        _st_ents = [e for rel in (_b.IsDecomposedBy or []) for e in (rel.RelatedObjects or []) if e.is_a(\'IfcBuildingStorey\')]\n                        if _st_ents:\n                            _elevs = sorted(float(e.Elevation or 0.0) for e in _st_ents)\n                            if len(set(round(x, 3) for x in _elevs)) < len(_elevs):\n                                errs.append(f\'IFC_STOREY_ELEVS ({_b.Name}): duplicate storey elevations {_elevs}\')\n                        if \'GrossFloorAreaM2\' in _dl and _b.GlobalId in _bx_map:\n                            _bb = _bx_map[_b.GlobalId]\n                            _meas = max(0.0, (_bb[1] - _bb[0]) * (_bb[3] - _bb[2])) * max(1, len(_st_ents))\n                            _decl = float(_dl[\'GrossFloorAreaM2\'])\n                            if _meas > 0 and abs(_decl - _meas) > 0.01 * _meas:\n                                errs.append(f\'IFC_GFA_MISMATCH ({_b.Name}): DCD_Layout.GrossFloorAreaM2={_decl:.1f}m2 vs measured={_meas:.1f}m2 (>1% tol)\')\n            except Exception:\n                pass\n            if _pset_gfa > 50 and _slab_area > 0 and abs(_pset_gfa - _slab_area) / max(_pset_gfa, 1.0) > 0.05:\n                errs.append(f\'IFC_GFA_MISMATCH: declared Pset GFA={_pset_gfa:.1f}m2 vs measured 3D slab/space area={_slab_area:.1f}m2\')\n            elif _declared_gfa_targets and _slab_area > 0:\n                _best_diff = min(abs(t - _slab_area) / max(t, 1.0) for t in _declared_gfa_targets)\n                if _best_diff > 0.05 and len(_declared_gfa_targets) == 1:\n                    errs.append(f\'IFC_GFA_MISMATCH: project target GFA={_declared_gfa_targets[0]:.1f}m2 vs measured 3D area={_slab_area:.1f}m2\')\n        if _is_dc and _zs and (max(_zs) - min(_zs) < 1.5):\n            errs.append(f\'FLAT_MODEL: Z span is only {max(_zs)-min(_zs):.2f}m\')\n        if _is_dc and _zs and (max(_zs) > 5.5 or max(_xs) > 45.0 or max(_ys) > 45.0):\n            errs.append(f\'DOUBLE_PLACEMENT_OFFSET: model extent X={max(_xs):.1f}m, Y={max(_ys):.1f}m, Z={max(_zs):.1f}m exceeds hall (~27x21x3.6m)\')\n        if _is_dc:\n            _sys_map = {}\n            for _rel in _m.by_type(\'IfcRelAssignsToGroup\'):\n                _grp = _rel.RelatingGroup\n                if not _grp or not _grp.is_a(\'IfcSystem\'):\n                    continue\n                _ent = _sys_map.setdefault(_grp.GlobalId, [_grp.Name or \'Sys\', []])\n                for _o in (_rel.RelatedObjects or []):\n                    if _o.is_a(\'IfcElectricDistributionBoard\') and (\'busway\' in ((_o.Name or \'\') + \' \' + (getattr(_o, \'ObjectType\', \'\') or \'\')).lower()):\n                        errs.append(f\'WRONG_ENTITY_CLASS: {_o.Name} must be IfcCableCarrierSegment/IfcFlowSegment, NOT IfcElectricDistributionBoard\')\n                    if _o.GlobalId in _bx_map and (_o.is_a(\'IfcDistributionFlowElement\') or _o.is_a(\'IfcFlowSegment\') or _o.is_a(\'IfcCableCarrierSegment\') or _o.is_a(\'IfcPipeSegment\') or _o.is_a(\'IfcCableSegment\')):\n                        _ent[1].append((_o, _bx_map[_o.GlobalId]))\n            _trays, _bws = [], []\n            _spr_boxes = [_bx_map[t.GlobalId] for t in (_m.by_type(\'IfcFireSuppressionTerminal\') + _m.by_type(\'IfcFlowTerminal\') + _m.by_type(\'IfcFlowController\')) if t.GlobalId in _bx_map and \'sprink\' in ((t.Name or \'\') + \' \' + (getattr(t, \'ObjectType\', \'\') or \'\')).lower()]\n            _rboxes = [_bx_map[r.GlobalId] for r in _m.by_type(\'IfcFurniture\') if r.GlobalId in _bx_map]\n            _row_spans = []\n            for _rb in sorted(_rboxes, key=lambda b: b[2]):\n                _ym = (_rb[2] + _rb[3]) * 0.5\n                if _row_spans and abs(_row_spans[-1][0] - _ym) < 1.0:\n                    _rs = _row_spans[-1]; _rs[1] = min(_rs[1], _rb[0]); _rs[2] = max(_rs[2], _rb[1])\n                else:\n                    _row_spans.append([_ym, _rb[0], _rb[1]])\n            for _gname, _pairs in _sys_map.values():\n                _sboxes = [_bx for _, _bx in _pairs]\n                for _o, _bx in _pairs:\n                    _zb = _bx[4]\n                    if 0.5 < _zb < 2.59:\n                        errs.append(f\'HEADROOM_VIOLATION: {_o.Name} bottom Z={_zb:.2f}m < 2.60m\'); break\n                    if _spr_boxes and _bx[5] > 0.5:\n                        _bad_spr = next((_sb for _sb in _spr_boxes if (_bx[1]+0.60 >= _sb[0] and _sb[1]+0.60 >= _bx[0] and _bx[3]+0.60 >= _sb[2] and _sb[3]+0.60 >= _bx[2] and _bx[5] > _sb[4] - 0.455)), None)\n                        if _bad_spr is not None:\n                            errs.append(f\'SPRINKLER_CLEARANCE_FAIL: {_o.Name} top Z={_bx[5]:.2f}m violates 460mm clearance below sprinkler Z={_bad_spr[4]:.2f}m\'); break\n                    _nm = ((_o.Name or \'\') + \' \' + (getattr(_o, \'ObjectType\', \'\') or \'\')).lower()\n                    if \'tray\' in _nm or \'ct\' in _nm or _o.is_a(\'IfcCableCarrierSegment\'): _trays.append((_o.Name, _bx))\n                    elif \'busway\' in _nm or \'bw\' in _nm: _bws.append((_o.Name, _bx))\n                if len(_sboxes) < 4 or (sum(max(_b[1]-_b[0], _b[3]-_b[2]) for _b in _sboxes) < 35.0):\n                    errs.append(f\'STUB_SYSTEM_SEGMENTS: {_gname} insufficient routing ({len(_sboxes)} segs)\')\n                for _ry, _rx0, _rx1 in _row_spans:\n                    _rlen = max(_rx1 - _rx0, 0.1)\n                    _near = [b for b in _sboxes if b[2] - 2.5 <= _ry <= b[3] + 2.5]\n                    _cov = sum(max(0.0, min(b[1], _rx1) - max(b[0], _rx0)) for b in _near)\n                    if _cov < 0.8 * _rlen:\n                        errs.append(f\'ROW_COVERAGE_FAIL: {_gname} only covers {_cov:.1f}/{_rlen:.1f}m (<80%) of rack row at Y={_ry:.1f}m\'); break\n                if len(_sboxes) >= 2:\n                    _unvis = set(range(len(_sboxes)))\n                    _comp_count = 0\n                    while _unvis:\n                        _comp_count += 1\n                        _start = min(_unvis); _unvis.remove(_start); _q = [_start]\n                        while _q:\n                            _u = _q.pop(); _bu = _sboxes[_u]\n                            for _v in list(_unvis):\n                                _bv = _sboxes[_v]\n                                if _bu[1]+0.25 >= _bv[0] and _bv[1]+0.25 >= _bu[0] and _bu[3]+0.25 >= _bv[2] and _bv[3]+0.25 >= _bu[2] and _bu[5]+0.25 >= _bv[4] and _bv[5]+0.25 >= _bu[4]:\n                                    _unvis.remove(_v); _q.append(_v)\n                    if _comp_count > 1:\n                        errs.append(f\'DISCONNECTED_SYSTEM: {_gname} split into {_comp_count} separate networks across {len(_sboxes)} segments (must be 1 connected graph!)\')\n            for _tn, _tb in _trays:\n                for _bn, _bb in _bws:\n                    _dx = max(_tb[0]-_bb[1], _bb[0]-_tb[1], 0.0)\n                    _dy = max(_tb[2]-_bb[3], _bb[2]-_tb[3], 0.0)\n                    _dz = max(_tb[4]-_bb[5], _bb[4]-_tb[5], 0.0)\n                    if max(_dx, _dy, _dz) < 0.295:\n                        errs.append(f\'SEPARATION_VIOLATION: {_tn} vs {_bn} gap < 300mm on all axes (dx={_dx:.2f}, dy={_dy:.2f}, dz={_dz:.2f}m)\'); break\n                else:\n                    continue\n                break\n            _chw_boxes = [_bx for _gn, _ps in _sys_map.values() if (\'chw\' in _gn.lower() or \'water\' in _gn.lower()) for _, _bx in _ps]\n            for _cr in (_m.by_type(\'IfcUnitaryEquipment\') + _m.by_type(\'IfcEnergyConversionDevice\') + _m.by_type(\'IfcFlowStorageDevice\')):\n                if _cr.GlobalId in _bx_map and \'crah\' in ((_cr.Name or \'\') + \' \' + (getattr(_cr, \'ObjectType\', \'\') or \'\')).lower():\n                    _cb = _bx_map[_cr.GlobalId]\n                    if _chw_boxes and not any(max(_cb[0]-_wb[1], _wb[0]-_cb[1], 0.0)**2 + max(_cb[2]-_wb[3], _wb[2]-_cb[3], 0.0)**2 <= 2.5**2 for _wb in _chw_boxes):\n                        errs.append(f\'CRAH_COVERAGE_FAIL: {_cr.Name} has no CHW pipe within 2.5m\'); break\n            for _pd in _m.by_type(\'IfcElectricDistributionBoard\'):\n                if _pd.GlobalId in _bx_map and \'pdu\' in ((_pd.Name or \'\') + \' \' + (getattr(_pd, \'ObjectType\', \'\') or \'\')).lower():\n                    _pb = _bx_map[_pd.GlobalId]\n                    for _wb in _chw_boxes:\n                        if _wb[1] > _pb[0] and _pb[1] > _wb[0] and _wb[3] > _pb[2] and _pb[3] > _wb[2] and _wb[5] > _pb[5] and _wb[4] < _pb[5] + 1.80:\n                            errs.append(f\'PDU_DEDICATED_SPACE_FAIL: CHW pipe inside 1.80m zone above {_pd.Name}\'); break\n        _tol = 0.002\n        _clashes = []\n        for _i in range(len(_boxes)):\n            _n1, _b1 = _boxes[_i]\n            for _j in range(_i + 1, len(_boxes)):\n                _n2, _b2 = _boxes[_j]\n                if _b1[1]-_b2[0] > _tol and _b2[1]-_b1[0] > _tol and _b1[3]-_b2[2] > _tol and _b2[3]-_b1[2] > _tol and _b1[5]-_b2[4] > _tol and _b2[5]-_b1[4] > _tol:\n                    _clashes.append(f\'{_n1} vs {_n2}\')\n                    if len(_clashes) >= 5: break\n            if len(_clashes) >= 5: break\n        if _clashes:\n            errs.append(\'3D_CLASHES: \' + \'; \'.join(_clashes))\n    except ImportError:\n        txt = open(ifc_p, \'r\', errors=\'replace\').read()\n        up = txt.upper()\n        reqs = [\'ISO-10303-21;\', \'HEADER;\', "FILE_SCHEMA((\'IFC4\'))", \'DATA;\', \'IFCPROJECT\', \'IFCSITE\', \'IFCBUILDING\', \'IFCRELAGGREGATES\', \'IFCEXTRUDEDAREASOLID\']\n        miss = [r for r in reqs if r not in up]\n        bad_ids = re.findall(r\'#[0-9]+[A-Za-z_][0-9A-Za-z_]*\', txt)\n        if bad_ids:\n            errs.append(f\'IFC_STEP_SYNTAX: non-integer STEP entity IDs {bad_ids[:5]}\')\n        elif miss:\n            errs.append(f\'IFC_STRUCTURE: missing {miss}\')\n        elif sz < 4500:\n            errs.append(f\'IFC_STUB_MODEL: only {sz}B (<4500B) — generate complete 3D site/building solids!\')\n        else:\n            bldg_ids = set(re.findall(r\'(#\\d+)\\s*=\\s*IFCBUILDING\\s*\\(\', up))\n            for _cm in re.finditer(r\'IFCRELCONTAINEDINSPATIALSTRUCTURE\\s*\\(([^;]+)\\);\', up):\n                if any(bid in _cm.group(1) for bid in bldg_ids):\n                    errs.append(\'IFC_HIERARCHY_ERROR: IfcBuilding placed in IFCRELCONTAINEDINSPATIALSTRUCTURE instead of IFCRELAGGREGATES!\')\n                    break\n    except Exception as _ie:\n        errs.append(f\'INVALID_IFC: {_ie}\')\n    return errs\n\ndef _verify_single_file(p, display_name=None, sibling_dir=None):\n    lbl = display_name or p\n    _bn_chk = os.path.basename(lbl.split(\'::\')[-1])\n    if re.search(r\'[_-]template\\.[^.]+$\', _bn_chk, re.I):\n        _clean_bn = re.sub(r\'[_-]template(?=\\.[^.]+$)\', \'\', _bn_chk, flags=re.I)\n        return [f\'FAIL TEMPLATE_NOT_RENAMED {lbl}: rename to {_clean_bn} (strip _template/-template) and remove template file from output/ and submission.zip!\']\n    if _bn_chk.lower() == \'readme.txt\' and (\'/output/\' in lbl or \'::\' in lbl or lbl.startswith(\'output/\')):\n        return [f\'FAIL TEMPLATE_NOT_RENAMED {lbl}: remove template README.txt from output/ and submission.zip!\']\n    if not os.path.exists(p) or os.path.getsize(p) == 0:\n        return [f\'FAIL MISSING_OR_EMPTY: {lbl}\']\n    sz = os.path.getsize(p)\n    out_lines = []\n    if p.endswith(\'.py\') and (\'/output/\' in p or p.startswith(\'output/\') or \'/submission/\' in p):\n        if os.path.basename(p) == \'solution.py\':\n            try:\n                import ast as _ast\n                _src = open(p, \'r\', errors=\'replace\').read()\n                _ast.parse(_src)\n                _errs = []\n                if \'ifcopenshell\' in _src:\n                    _tmp_ifc = \'/tmp/_verify_sol.ifc\'\n                    _r = subprocess.run([\'python3\', p, _tmp_ifc], capture_output=True, text=True, timeout=60)\n                    if _r.returncode != 0 or not os.path.exists(_tmp_ifc):\n                        _errs.append(f\'execution failed rc={_r.returncode}: {_r.stderr[-300:]}\')\n                    else:\n                        _errs.extend(_verify_ifc_path(_tmp_ifc, src_hint=_src))\n                        try: os.remove(_tmp_ifc)\n                        except Exception: pass\n                if _errs:\n                    out_lines.append(f\'FAIL SOLUTION_PY {lbl}: \' + \'; \'.join(_errs))\n                else:\n                    out_lines.append(f\'PASS SOLUTION_PY {lbl} ({sz}B)\')\n            except Exception as e:\n                out_lines.append(f\'FAIL SOLUTION_PY_SYNTAX {lbl}: {e}\')\n        else:\n            out_lines.append(f\'FAIL SCRIPT_IN_OUTPUT {lbl}: do not leave helper .py scripts in output/\')\n        return out_lines\n\n    if p.endswith(\'.zip\'):\n        try:\n            with zipfile.ZipFile(p) as z:\n                bad, seen_hashes = [], {}\n                _members = [n for n in z.namelist() if not n.endswith(\'/\')]\n                if not _members:\n                    return [f\'FAIL EMPTY_ZIP {lbl}: zip archive has 0 files!\']\n                # Real-grader archive layout checks (Div 26 specs/*.docx + root design_basis.xlsx; MV root conveyance_study.xlsx)\n                _low_mems = [m.lower() for m in _members]\n                if any(m.endswith(\'design_basis.xlsx\') for m in _low_mems) and any(m.endswith(\'.docx\') for m in _low_mems):\n                    _bad_docxs = [m for m in _members if m.lower().endswith(\'.docx\') and not re.search(r\'(^|/)specs/[^/]+$\', m.lower())]\n                    if _bad_docxs:\n                        bad.append(f\'ZIP_LAYOUT_ERROR: Division 26 .docx files must be inside specs/ subfolder (found at {_bad_docxs[:4]})\')\n                if _low_mems and all(m.startswith((\'output/\', \'submission/\')) for m in _low_mems):\n                    bad.append(\'ZIP_NESTED_DELIVERABLE: deliverables must sit at archive root, not wrapped inside output/ or submission/!\')\n                if any(os.path.basename(m) == \'conveyance_study.xlsx\' for m in _low_mems) and not any(m == \'conveyance_study.xlsx\' for m in _low_mems):\n                    bad.append(\'ZIP_LAYOUT_ERROR: conveyance_study.xlsx must be at the archive root!\')\n                if any(os.path.basename(m) == \'disposition_register.csv\' for m in _low_mems):\n                    _eor_req = {\'disposition_register.csv\', \'sheet_index.csv\', \'revision_log.csv\', \'issue_plan.csv\', \'continuation_sheet.md\', \'constraint_register.xlsx\', \'design_basis.md\'}\n                    _eor_miss = sorted(_eor_req - set(_low_mems))\n                    if _eor_miss:\n                        bad.append(f\'EOR_ZIP_MISSING_FILES: missing {_eor_miss} at submission.zip root!\')\n                    if \'design_basis.md\' in _low_mems:\n                        _db_m = [m for m in _members if m.lower() == \'design_basis.md\'][0]\n                        _db_txt = z.read(_db_m).decode(\'utf-8\', errors=\'replace\')\n                        if \'Z-ANNO-\' in _db_txt:\n                            bad.append(\'EOR_FORBIDDEN_Z_ANNO: design_basis.md cites Z-ANNO-* revision layers; use G-ANNO-REVC and G-ANNO-REVS per FC 1-300-09N!\')\n                if any(\'flush\' in m for m in _low_mems) and any(m.endswith(\'.xlsx\') or m.endswith(\'.md\') for m in _low_mems):\n                    _pcw_blob = \'\\n\'.join(z.read(m).decode(\'utf-8\', errors=\'replace\') for m in _members if m.lower().endswith((\'.md\', \'.csv\', \'.json\', \'.txt\')))\n                    if re.search(r\'\\bFS-600\\b(?!-[A-Z])\', _pcw_blob):\n                        bad.append(\'PCW_BARE_SKID_ID: use real skid IDs (e.g. FS-600-A / FS-600-B), never bare FS-600!\')\n                if any(m.startswith(\'specs/\') and m.endswith(\'.docx\') for m in _low_mems) and _expected_div26_sections:\n                    _zip_d26 = {re.sub(r\'\\s+\', \' \', m.group(0).strip()) for fn in _members if fn.lower().endswith(\'.docx\') for m in _DIV26_PAT.finditer(fn)}\n                    _extra_d26 = sorted(_zip_d26 - _expected_div26_sections)\n                    if _extra_d26:\n                        bad.append(f\'DIV26_OUT_OF_SCOPE_SPECS: unexpected spec sections {_extra_d26[:4]} not in project scope {_expected_div26_sections}\')\n                with tempfile.TemporaryDirectory() as _ztd:\n                    for n in _members:\n                        data = z.read(n)\n                        if len(data) == 0:\n                            bad.append(f\'{n}: 0 bytes\')\n                            continue\n                        _sib = os.path.join(os.path.dirname(p) or \'.\', os.path.basename(n))\n                        if os.path.isfile(_sib) and (os.path.getsize(_sib) != len(data) or os.path.getmtime(_sib) > os.path.getmtime(p) + 2):\n                            bad.append(f\'STALE_SUBMISSION_ZIP: {n} inside zip is stale vs {_sib} — re-pack {lbl}!\')\n                        h = hash(data)\n                        if len(data) > 500 and h in seen_hashes:\n                            bad.append(f\'{n}: identical copy of {seen_hashes[h]} (must be distinct)\')\n                        seen_hashes[h] = n\n                        if n.endswith(\'.txt\') and len(data.strip()) < 200:\n                            bad.append(f\'{n}: stub/test txt file ({len(data)}B) — remove temp files from submission.zip\')\n                            continue\n                        _ext_p = os.path.join(_ztd, os.path.basename(n))\n                        with open(_ext_p, \'wb\') as _ef:\n                            _ef.write(data)\n                        # Deep-validate every member inside submission.zip using the full validators!\n                        _m_res = _verify_single_file(_ext_p, display_name=f\'{lbl}::{n}\', sibling_dir=_ztd)\n                        for _ml in _m_res:\n                            if _ml.startswith(\'FAIL \'):\n                                bad.append(_ml[5:])\n                if bad:\n                    out_lines.append(f\'FAIL ZIP {lbl} ({sz}B): \' + \'; \'.join(bad[:10]))\n                else:\n                    out_lines.append(f\'PASS ZIP {lbl} ({sz}B): members={_members}\')\n        except Exception as e:\n            out_lines.append(f\'FAIL CORRUPT_ZIP {lbl}: {e}\')\n        return out_lines\n\n    if p.endswith(\'.xlsx\'):\n        try:\n            with zipfile.ZipFile(p) as xz:\n                xz.testzip()\n                sheets = [s for s in xz.namelist() if s.startswith(\'xl/worksheets/sheet\') and s.endswith(\'.xml\')]\n                tot_rows = sum(xz.read(s).count(b\'<row \') + xz.read(s).count(b\'<row>\') for s in sheets)\n                _wb_xml = _ET.fromstring(xz.read(\'xl/workbook.xml\'))\n                _out_sheets = [e.attrib.get(\'name\', \'\') for e in _wb_xml.iter() if e.tag.endswith(\'sheet\')]\n                _tpl_mismatch = []\n                _matched_tpls = []\n                for _tp in _tpl_files:\n                    if not _tp.lower().endswith(\'.xlsx\'):\n                        continue\n                    _tbase = os.path.basename(_tp).lower().replace(\'_template\', \'\').replace(\'-template\', \'\').replace(\'.xlsx\', \'\')\n                    _pbase = os.path.basename(p).lower().replace(\'.xlsx\', \'\')\n                    if _tbase and (_tbase in _pbase or _pbase in _tbase):\n                        _matched_tpls.append(_tp)\n                        with zipfile.ZipFile(_tp) as tz:\n                            _twb = _ET.fromstring(tz.read(\'xl/workbook.xml\'))\n                            _tsheets = [e.attrib.get(\'name\', \'\') for e in _twb.iter() if e.tag.endswith(\'sheet\')]\n                            _miss_s = [s for s in _tsheets if s not in _out_sheets]\n                            if _miss_s:\n                                _tpl_mismatch.append(f\'missing template sheets {_miss_s} from {_tp} (found {_out_sheets})\')\n                _xl_errs = []\n                for _xn in [\'xl/sharedStrings.xml\'] + [s for s in sheets]:\n                    if _xn in xz.namelist():\n                        _xraw = xz.read(_xn).decode(\'utf-8\', errors=\'replace\')\n                        for _etok in (\'#REF!\', \'#NAME?\', \'#VALUE!\', \'#DIV/0!\', \'#NUM!\', \'TODO\', \'TBD\', \'[INSERT\', \'PLACEHOLDER\'):\n                            if _etok in _xraw:\n                                _xl_errs.append(f\'{_etok} in {_xn}\')\n                        if any(k in os.path.basename(p).lower() for k in (\'constraint\', \'design\', \'register\')) and \'INFEASIBLE\' in _xraw.upper():\n                            _xl_errs.append(f\'INFEASIBLE marker in {_xn}\')\n                # Evaluate formulas via LibreOffice if available, else read cached values\n                _eval_path = p\n                _sdata = []\n                _soff = shutil.which(\'soffice\') or shutil.which(\'libreoffice\')\n                if _soff:\n                    try:\n                        with tempfile.TemporaryDirectory() as _td:\n                            _rc = subprocess.run([_soff, \'--headless\', \'--convert-to\', \'xlsx\', \'--outdir\', _td, p], capture_output=True, timeout=25)\n                            _cand = os.path.join(_td, os.path.basename(p))\n                            if _rc.returncode == 0 and os.path.exists(_cand):\n                                _sdata = _read_xlsx_rows(_cand)\n                    except Exception:\n                        pass\n                if not _sdata:\n                    _sdata = _read_xlsx_rows(_eval_path)\n                # Extract template constraint IDs if a matching template exists\n                _tpl_ids_for_wb = set()\n                for _mtp in _matched_tpls:\n                    for _, _mrows in _read_xlsx_rows(_mtp):\n                        for _mr in _mrows:\n                            _tpl_ids_for_wb.update(_extract_ids(\' \'.join(str(c or \'\') for c in _mr)))\n                _is_reg_file = (\'constraint\' in os.path.basename(p).lower() or os.path.basename(p).lower() in (\'register.csv\', \'register.xlsx\', \'register.json\'))\n                for _sn_o, _rows_o in _sdata[:10]:\n                    if not _rows_o:\n                        continue\n                    _hi_o = next((i for i, r in enumerate(_rows_o) if sum(1 for c in r if c is not None and str(c).strip()) >= 2), 0)\n                    _hdr_o = [str(c or \'\').strip() for c in _rows_o[_hi_o]]\n                    _hdr_low = [h.lower() for h in _hdr_o]\n                    _body_o = _rows_o[_hi_o + 1:]\n                    for _ri_o, _r_o in enumerate(_body_o, _hi_o + 2):\n                        for _ci_o, _v_o in enumerate(_r_o):\n                            if _ci_o >= len(_hdr_low) or _v_o is None:\n                                continue\n                            _hk = _hdr_low[_ci_o]; _vs = str(_v_o).strip().upper()\n                            if _vs in (\'#REF!\', \'#NAME?\', \'#VALUE!\', \'#DIV/0!\', \'#NUM!\', \'#N/A\', \'INF\', \'INFINITY\', \'NAN\'):\n                                _xl_errs.append(f\'EVAL_FORMULA_ERR {_sn_o}!R{_ri_o} {_hk}={_v_o}\')\n                            elif any(w in _hk for w in (\'status\', \'pass\', \'feasible\', \'compliance\')) and _vs in (\'FAIL\', \'NO-GO\', \'INFEASIBLE\', \'UNSAFE\', \'FALSE\'):\n                                _xl_errs.append(f\'XLSX_FEASIBILITY_VIOLATION {_sn_o}!R{_ri_o} {_hk}={_v_o}\')\n                            elif any(w in _hk for w in (\'utilization\', \'dc_ratio\', \'d_c\', \'demand_capacity\')):\n                                try:\n                                    if float(str(_v_o).rstrip(\'%\')) > (100.1 if \'%\' in str(_v_o) else 1.001):\n                                        _xl_errs.append(f\'XLSX_FEASIBILITY_VIOLATION {_sn_o}!R{_ri_o} {_hk}={_v_o}\')\n                                except Exception:\n                                    pass\n                    # Constraint register audit (coverage + precision >= 0.85)\n                    if _is_reg_file or any(k in _sn_o.lower() for k in (\'constraint\', \'register\', \'requirement\')):\n                        _xl_errs.extend(_audit_constraint_register(f\'{os.path.basename(p)}!{_sn_o}\', _body_o, _hdr_o, _tpl_ids_for_wb))\n                    # DesignBasis / Drifts completeness check (roof-deck H15..H18, H21)\n                    if _sn_o.lower() in (\'designbasis\', \'design_basis\') and len(_hdr_low) >= 2 and _hdr_low[0] == \'key\':\n                        _blank_keys = [str(r[0]) for r in _body_o if r and r[0] is not None and str(r[0]).strip() and (len(r) < 2 or r[1] is None or not str(r[1]).strip())]\n                        if _blank_keys:\n                            _xl_errs.append(f\'XLSX_BLANK_DESIGN_BASIS ({_sn_o}): empty values for {_blank_keys[:8]}\')\n                        for _br in _body_o:\n                            if _br and _br[0] is not None and len(_br) >= 2 and _br[1] is not None:\n                                _bk_u = str(_br[0]).strip().upper()\n                                if _bk_u in _src_basis_hints and _src_basis_hints[_bk_u]:\n                                    try:\n                                        _bval = float(str(_br[1]).strip())\n                                        _cands = sorted(_src_basis_hints[_bk_u])\n                                        if all(abs(_bval - _c) > max(0.5, 0.12 * abs(_c)) for _c in _cands):\n                                            _xl_errs.append(f\'XLSX_DESIGN_BASIS_MISMATCH ({_sn_o}): {_bk_u}={_bval} disagrees with non-superseded project doc value(s) {_cands[:5]} — verify governing basis!\')\n                                    except Exception:\n                                        pass\n                    elif _sn_o.lower() == \'drifts\' and len(_hdr_low) >= 4:\n                        _blank_drifts = [str(r[0]) for r in _body_o if r and r[0] is not None and str(r[0]).strip() and any(ci >= len(r) or r[ci] is None or not str(r[ci]).strip() for ci in range(2, min(5, len(_hdr_low))))]\n                        if _blank_drifts:\n                            _xl_errs.append(f\'XLSX_BLANK_DRIFTS ({_sn_o}): empty drift surcharge/band for {_blank_drifts[:6]}\')\n                    # Structural roof-deck / diaphragm grid audit (H10/H12/H14)\n                    _xl_errs.extend(_audit_structural_grid(f\'{os.path.basename(p)}!{_sn_o}\', _body_o, _hdr_o))\n                    # Electrical & Mechanical engineering table audit\n                    _xl_errs.extend(_audit_engineering_table(f\'{os.path.basename(p)}!{_sn_o}\', _body_o, _hdr_o))\n                _bn_xl = os.path.basename(p).lower()\n                _out_sheets_low = {s.lower() for s in _out_sheets}\n                if _bn_xl == \'calc_book.xlsx\' and any(\'front_sheet\' in s or \'duct_assignment\' in s for s in _out_sheets_low):\n                    _miss_cb = [s for s in (\'front_sheet\', \'duct_assignment\', \'cost_ledger\') if s not in _out_sheets_low]\n                    if _miss_cb: _xl_errs.append(f\'LV_CALC_BOOK_MISSING_SHEETS: {_miss_cb}\')\n                if _bn_xl == \'conveyance_study.xlsx\':\n                    if len(_out_sheets) < 11: _xl_errs.append(f\'MV_MISSING_SHEETS: conveyance_study.xlsx has {len(_out_sheets)} sheets (need 11)\')\n                    _has_live_f = any(b\'<f\' in xz.read(s) for s in sheets)\n                    if not _has_live_f: _xl_errs.append(\'MV_MISSING_LIVE_FORMULAS: conveyance_study.xlsx has 0 Excel formulas (need live = formulas on Alternatives/LaborRates)!\')\n                if _bn_xl == \'design_basis.xlsx\' and _has_ufgs_input:\n                    _miss_db = [s for s in (\'sections\', \'feeders\', \'shortcircuit\', \'photometric\', \'stepload\', \'register\', \'findings\') if s not in _out_sheets_low]\n                    if _miss_db: _xl_errs.append(f\'DIV26_DESIGN_BASIS_MISSING_SHEETS: {_miss_db}\')\n                if _bn_xl == \'lateral_schedule.xlsx\' and len(_out_sheets) < 9:\n                    _xl_errs.append(f\'WIND_LATERAL_SCHEDULE_SHEETS: got {len(_out_sheets)} sheets (need 9)\')\n                if _bn_xl == \'seismic_calculations.xlsx\' and len(_out_sheets) < 6:\n                    _xl_errs.append(f\'SEISMIC_CALC_SHEETS: got {len(_out_sheets)} sheets (need 6)\')\n                if _bn_xl.startswith(\'ct_calc\') and len(_out_sheets) < 5:\n                    _xl_errs.append(f\'CT_CALC_MISSING_SHEETS: got {len(_out_sheets)} sheets (need 5)\')\n                if _bn_xl.startswith(\'ct_calc\'):\n                    for _sn_ct, _rows_ct in _sdata:\n                        if not _rows_ct: continue\n                        _h_ct = [str(c or \'\').strip().lower() for c in _rows_ct[0]]\n                        _hr_col = next((i for i, h in enumerate(_h_ct) if h in (\'hours\', \'bin_hours\', \'annual_hours\')), None)\n                        if _hr_col is not None:\n                            _hvals = []\n                            for _rct in _rows_ct[1:]:\n                                if _hr_col < len(_rct) and _rct[_hr_col] is not None:\n                                    try: _hvals.append(float(_rct[_hr_col]))\n                                    except Exception: pass\n                            if len(_hvals) >= 4 and abs(sum(_hvals) - 8760.0) > 100.0 and abs(sum(_hvals)/2.0 - 8760.0) > 100.0:\n                                _xl_errs.append(f\'CT_HOURS_SUM_ERROR ({_sn_ct}): sum(Hours)={sum(_hvals):.1f} != 8760\')\n                _min_xrows = 12 if _is_reg_file else max(4, len(sheets) * 2)\n                if _tpl_mismatch:\n                    out_lines.append(f\'FAIL TEMPLATE_MISMATCH {lbl}: \' + \'; \'.join(_tpl_mismatch))\n                elif _xl_errs:\n                    out_lines.append(f\'FAIL EXCEL_FORMULA_OR_STUB_ERROR {lbl}: \' + \'; \'.join(_xl_errs[:8]))\n                elif tot_rows < _min_xrows:\n                    out_lines.append(f\'FAIL STUB_XLSX {lbl} ({sz}B): only {tot_rows} rows across {len(sheets)} sheets — populate all rows!\')\n                else:\n                    out_lines.append(f\'PASS XLSX {lbl} ({sz}B, sheets={len(sheets)}, rows={tot_rows})\')\n        except Exception as e:\n            out_lines.append(f\'FAIL INVALID_XLSX {lbl}: {e}\')\n        return out_lines\n\n    if p.endswith(\'.ifc\'):\n        _ifc_errs = _verify_ifc_path(p)\n        if _ifc_errs:\n            out_lines.append(f\'FAIL IFC_AUDIT {lbl}: \' + \'; \'.join(_ifc_errs[:8]))\n        else:\n            out_lines.append(f\'PASS IFC {lbl} ({sz}B)\')\n        return out_lines\n\n    if p.endswith(\'.csv\'):\n        try:\n            _lines = [ln for ln in open(p, \'r\', errors=\'replace\').read().splitlines() if ln.strip()]\n            _txt = \'\\n\'.join(_lines)\n            _sdir = sibling_dir or os.path.dirname(p)\n            _takeoff_p = os.path.join(_sdir, \'takeoff.csv\')\n            _bom_min = 20 if (os.path.basename(p).lower() == \'bom.csv\' and os.path.exists(_takeoff_p) and len(open(_takeoff_p, errors=\'replace\').read().splitlines()) >= 8) else 2\n            _tcsv_hits = [tp for tp in _tpl_files if os.path.basename(tp).lower() == os.path.basename(p).lower()]\n            _miss_cols = []\n            _thdr = []\n            if _tcsv_hits and _lines:\n                _thdr = next(csv.reader([open(_tcsv_hits[0], errors=\'replace\').read().splitlines()[0]]), [])\n                _ohdr = next(csv.reader([_lines[0]]), [])\n                _miss_cols = [c for c in _thdr if c and c not in _ohdr]\n            _csv_err = []\n            _parsed_all = list(csv.reader(_lines))\n            _hdr_csv = _parsed_all[0] if _parsed_all else []\n            _body_csv = _parsed_all[1:] if len(_parsed_all) > 1 else []\n            _rows = list(csv.DictReader(_lines))\n            _bn_csv = os.path.basename(p).lower()\n            if _bn_csv == \'takeoff.csv\' and _rows:\n                _seen_tm = set(); _dup_tm = []\n                for _tr in _rows:\n                    _tm = (_tr.get(\'type_mark\') or \'\').strip()\n                    if _tm and _tm in _seen_tm: _dup_tm.append(_tm)\n                    if _tm: _seen_tm.add(_tm)\n                if _dup_tm: _csv_err.append(f\'TAKEOFF_DUPLICATE_TYPE_MARK: duplicate type_mark rows {sorted(set(_dup_tm))[:6]}\')\n            if _bn_csv == \'wire_schedule.csv\' and _rows:\n                if len(_hdr_csv) < 27:\n                    _csv_err.append(f\'LV_WIRE_SCHEDULE_COLS: got {len(_hdr_csv)} columns (need 27)\')\n                _large_sizes = set()\n                _small_awg = {\'14\', \'#14\', \'12\', \'#12\', \'10\', \'#10\', \'8\', \'#8\', \'6\', \'#6\', \'4\', \'#4\', \'3\', \'#3\', \'2\', \'#2\', \'1\', \'#1\'}\n                for _wi, _wr in enumerate(_rows, 2):\n                    _sz_v = str(_wr.get(\'conductor_size\') or _wr.get(\'phase_size\') or _wr.get(\'size\') or \'\').strip().upper()\n                    _mat_v = str(_wr.get(\'conductor_material\') or _wr.get(\'material\') or \'\').strip().upper()\n                    _sets_v = str(_wr.get(\'sets\') or _wr.get(\'parallel_sets\') or \'1\').strip()\n                    if _sz_v in (\'6\', \'#6\', \'6 AWG\') and _mat_v and (\'AL\' in _mat_v and \'CU\' not in _mat_v):\n                        _csv_err.append(f\'LV_WIRE_6AWG_ALUMINUM R{_wi}: #6 AWG must be CU-only!\')\n                    try:\n                        if int(float(_sets_v)) > 1 and _sz_v.replace(\' AWG\', \'\') in _small_awg:\n                            _csv_err.append(f\'LV_PARALLEL_UNDERSIZED R{_wi}: parallel sets={_sets_v} requires >=1/0 (got {_sz_v})\')\n                    except Exception: pass\n                    if _sz_v and _sz_v.replace(\' AWG\', \'\') not in _small_awg:\n                        _large_sizes.add(_sz_v)\n                if len(_large_sizes) > 5:\n                    _csv_err.append(f\'LV_TOO_MANY_LARGE_SIZES: {len(_large_sizes)} distinct >=1/0 sizes ({sorted(_large_sizes)}) exceeds limit 5\')\n            if _bn_csv == \'revision_log.csv\' and _rows:\n                for _ei, _er in enumerate(_rows, 2):\n                    _dv = str(_er.get(\'DATE\') or _er.get(\'date\') or \'\').strip()\n                    if _dv and not re.match(r\'^(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\\s+\\d{4}$\', _dv):\n                        _csv_err.append(f\'EOR_DATE_FORMAT_ERROR R{_ei}: DATE={_dv!r} must match MMM YYYY (e.g. OCT 2026)\')\n            if _bn_csv == \'disposition_register.csv\' and _rows:\n                for _ei, _er in enumerate(_rows, 2):\n                    _disp = str(_er.get(\'DISPOSITION\') or _er.get(\'disposition\') or \'\').strip().upper()\n                    _res = str(_er.get(\'RESOLUTION\') or _er.get(\'resolution\') or \'\').strip()\n                    if \'NON_CONCUR\' in _disp or \'NON-CONCUR\' in _disp:\n                        if len(_res.split()) < 6:\n                            _csv_err.append(f\'EOR_NON_CONCUR_SHORT_RATIONALE R{_ei}: NON_CONCUR resolution needs >=6 words (got {len(_res.split())})\')\n            if _bn_csv == \'construction_sequence.csv\' and _rows:\n                _act_ids = {str(_r.get(\'activity_id\') or _r.get(\'id\') or \'\').strip() for _r in _rows if str(_r.get(\'activity_id\') or _r.get(\'id\') or \'\').strip()}\n                for _si, _sr_c in enumerate(_rows, 2):\n                    _dur = _sr_c.get(\'duration_days\') or _sr_c.get(\'duration\')\n                    if _dur is not None and str(_dur).strip():\n                        try:\n                            if float(_dur) <= 0: _csv_err.append(f\'SEQ_NONPOSITIVE_DURATION R{_si}: {_dur}\')\n                        except Exception: pass\n                    _pred = str(_sr_c.get(\'predecessors\') or _sr_c.get(\'predecessor\') or \'\').strip()\n                    if _pred and _pred.lower() not in (\'none\', \'n/a\', \'-\', \'0\') and _act_ids:\n                        for _pr_id in re.split(r\'[;,\\s]+\', _pred):\n                            if _pr_id and _pr_id not in _act_ids:\n                                _csv_err.append(f\'SEQ_PREDECESSOR_INVALID R{_si}: unknown predecessor {_pr_id}\')\n            if os.path.basename(p).lower() == \'bom.csv\' and os.path.exists(_takeoff_p):\n                _t_marks = {(r.get(\'type_mark\') or \'\').strip() for r in csv.DictReader(open(_takeoff_p, errors=\'replace\')) if (r.get(\'type_mark\') or \'\').strip()}\n                _b_marks = {(r.get(\'for_type_mark\') or \'\').strip() for r in _rows if (r.get(\'for_type_mark\') or \'\').strip()}\n                _uncov = sorted(_t_marks - _b_marks)\n                if _uncov:\n                    _csv_err.append(f\'uncovered takeoff type_marks in bom.csv: {_uncov[:6]}\')\n                _bad_tm = [m for m in (_t_marks | _b_marks) if any(m.upper().startswith(px) for px in (\'DEV-\', \'BOX-\', \'CONDUIT-\', \'WIRE-\'))]\n                if _bad_tm:\n                    _csv_err.append(f\'BOM part code leaked into type_mark/for_type_mark: {_bad_tm[:4]}\')\n                if any(\'for_type_mark\' in r for r in _rows) and not any((r.get(\'for_type_mark\') or \'\').strip().upper() == \'(PURCHASE)\' for r in _rows):\n                    _csv_err.append(\'BOM_MISSING_PURCHASE_ROWS: bom.csv needs both attribution rows AND (PURCHASE) summary rows in for_type_mark!\')\n            if os.path.basename(p).lower() in (\'takeoff.csv\', \'locations.csv\', \'bom.csv\') and _rows:\n                _q_vals = [float(str(_r.get(\'count\') or _r.get(\'qty\') or _r.get(\'quantity\') or \'0\').strip()) for _r in _rows if str(_r.get(\'count\') or _r.get(\'qty\') or _r.get(\'quantity\') or \'\').strip().replace(\'.\', \'\', 1).isdigit()]\n                if _q_vals and sum(_q_vals) <= 0:\n                    _csv_err.append(\'ALL_ZERO_QUANTITIES: total qty/count is 0 — extract real positive counts!\')\n            if os.path.basename(p).lower() == \'locations.csv\' and os.path.exists(_takeoff_p):\n                try:\n                    _t_cnt = {}\n                    for _tr in csv.DictReader(open(_takeoff_p, errors=\'replace\')):\n                        _tm = (_tr.get(\'type_mark\') or \'\').strip()\n                        _qv = _tr.get(\'count\') or _tr.get(\'qty\') or _tr.get(\'quantity\') or \'\'\n                        if _tm and str(_qv).strip().isdigit():\n                            _t_cnt[_tm] = _t_cnt.get(_tm, 0) + int(str(_qv).strip())\n                    _l_cnt = {}\n                    for _lr in _rows:\n                        _lm = (_lr.get(\'type_mark\') or \'\').strip()\n                        _lqv = str(_lr.get(\'count\') or _lr.get(\'qty\') or _lr.get(\'quantity\') or \'\').strip()\n                        if _lm:\n                            _l_cnt[_lm] = _l_cnt.get(_lm, 0) + (int(_lqv) if _lqv.isdigit() else 1)\n                    for _k, _v in _t_cnt.items():\n                        if _l_cnt.get(_k, 0) != _v:\n                            _csv_err.append(f\'locations.csv count({_k})={_l_cnt.get(_k, 0)} != takeoff.csv qty={_v}\')\n                except Exception:\n                    pass\n            for _ri, _r in enumerate(_rows[:250]):\n                if os.path.basename(p).lower() == \'locations.csv\' and \'grid_bay\' in _r and not (_r.get(\'grid_bay\') or \'\').strip():\n                    _csv_err.append(f\'row {_ri+1}: empty grid_bay in locations.csv\')\n                _q, _uc, _ec = _r.get(\'qty\') or _r.get(\'quantity\'), _r.get(\'unit_cost\') or _r.get(\'unit_price\'), _r.get(\'extended_cost\') or _r.get(\'total_cost\')\n                if _q and _uc and _ec:\n                    try:\n                        if abs(float(_q) * float(_uc) - float(_ec)) > max(0.05, 0.01 * abs(float(_ec))):\n                            _csv_err.append(f\'row {_ri+1}: {_q}*{_uc}!={_ec}\')\n                    except Exception:\n                        pass\n                _bq, _oq = _r.get(\'base_qty\'), _r.get(\'order_qty\')\n                if _bq and _oq:\n                    try:\n                        if float(_oq) < float(_bq) - 1e-6:\n                            _csv_err.append(f\'row {_ri+1}: order_qty({_oq}) < base_qty({_bq})\')\n                    except Exception:\n                        pass\n                for _fk, _fv in _r.items():\n                    _fkl = (_fk or \'\').lower(); _fvs = (_fv or \'\').strip().upper()\n                    if any(w in _fkl for w in (\'status\', \'pass\', \'feasible\', \'compliance\')) and _fvs in (\'FAIL\', \'NO-GO\', \'INFEASIBLE\', \'UNSAFE\', \'FALSE\'):\n                        _csv_err.append(f\'FEASIBILITY_VIOLATION row {_ri+1} {_fk}={_fv}\')\n                    elif any(w in _fkl for w in (\'utilization\', \'dc_ratio\', \'d_c\', \'demand_capacity\')):\n                        try:\n                            if float(str(_fv).rstrip(\'%\')) > (100.1 if \'%\' in str(_fv) else 1.001):\n                                _csv_err.append(f\'FEASIBILITY_VIOLATION row {_ri+1} {_fk}={_fv}\')\n                        except Exception:\n                            pass\n                    elif any(w in _fkl for w in (\'margin\', \'slack\')):\n                        try:\n                            if float(str(_fv).rstrip(\'%\')) < -1e-4:\n                                _csv_err.append(f\'FEASIBILITY_VIOLATION row {_ri+1} {_fk}={_fv}\')\n                        except Exception:\n                            pass\n            if (\'constraint\' in os.path.basename(p).lower() or os.path.basename(p).lower() in (\'register.csv\', \'register.xlsx\', \'register.json\')):\n                _csv_err.extend(_audit_constraint_register(os.path.basename(p), _body_csv, _hdr_csv, _tpl_req_ids))\n            _csv_err.extend(_audit_structural_grid(os.path.basename(p), _body_csv, _hdr_csv))\n            _csv_err.extend(_audit_engineering_table(os.path.basename(p), _body_csv, _hdr_csv))\n            _csv_stem = os.path.splitext(os.path.basename(p).lower())[0]\n            _sc_def = _schema_defs.get(_csv_stem)\n            if isinstance(_sc_def, dict) and isinstance(_sc_def.get(\'columns\'), list):\n                _hdr_norm = {re.sub(r\'[^a-z0-9]\', \'\', str(c).lower()) for c in _hdr_csv}\n                _miss_sc = [c for c in _sc_def[\'columns\'] if re.sub(r\'[^a-z0-9]\', \'\', str(c).lower()) not in _hdr_norm]\n                if _miss_sc:\n                    _csv_err.append(f\'SCHEMA_CSV_MISMATCH missing columns={_miss_sc[:8]}\')\n            if _miss_cols:\n                out_lines.append(f\'FAIL TEMPLATE_CSV_MISMATCH {lbl}: missing template columns {_miss_cols} (expected {_thdr})\')\n            elif len(_lines) < _bom_min:\n                out_lines.append(f\'FAIL STUB_CSV {lbl}: only {len(_lines)} row(s) (need >= {_bom_min}) — include ALL project rows!\')\n            elif any(tok in _txt for tok in (\'TODO\', \'TBD\', \'[INSERT\', \'PLACEHOLDER\')):\n                out_lines.append(f\'FAIL PLACEHOLDER_CSV {lbl}: contains TODO/TBD/PLACEHOLDER!\')\n            elif _csv_err:\n                out_lines.append(f\'FAIL CSV_INTEGRITY {lbl}: \' + \'; \'.join(_csv_err[:6]))\n            else:\n                out_lines.append(f\'PASS CSV {lbl} ({sz}B, rows={len(_lines)})\')\n        except Exception as e:\n            out_lines.append(f\'FAIL INVALID_CSV {lbl}: {e}\')\n        return out_lines\n\n    if p.endswith(\'.docx\'):\n        try:\n            with zipfile.ZipFile(p) as dx:\n                dx.testzip()\n                _dnames = set(dx.namelist())\n                _ooxml_errs = []\n                if \'[Content_Types].xml\' not in _dnames:\n                    _ooxml_errs.append(\'missing [Content_Types].xml\')\n                else:\n                    _ct_raw = dx.read(\'[Content_Types].xml\').decode(\'utf-8\', errors=\'replace\')\n                    _ET.fromstring(_ct_raw)\n                    if \'wordprocessingml.document.main+xml\' not in _ct_raw:\n                        _ooxml_errs.append(\'[Content_Types].xml missing wordprocessingml.document.main+xml\')\n                if \'_rels/.rels\' not in _dnames:\n                    _ooxml_errs.append(\'missing _rels/.rels\')\n                else:\n                    _rl_raw = dx.read(\'_rels/.rels\').decode(\'utf-8\', errors=\'replace\')\n                    _ET.fromstring(_rl_raw)\n                    if \'officeDocument\' not in _rl_raw:\n                        _ooxml_errs.append(\'_rels/.rels missing officeDocument relationship\')\n                if \'word/document.xml\' not in _dnames:\n                    _ooxml_errs.append(\'missing word/document.xml\')\n                if _ooxml_errs:\n                    out_lines.append(f\'FAIL DOCX_MALFORMED_OOXML {lbl}: \' + \'; \'.join(_ooxml_errs))\n                    return out_lines\n                _dtxt = \' \'.join(_ET.fromstring(dx.read(\'word/document.xml\')).itertext())\n                _dtxt_up = _dtxt.upper()\n                _dphys_miss = []\n                for _sr in _scan_roots:\n                    for _cf in glob.glob(os.path.join(_sr, \'**\', \'controlDict\'), recursive=True) + glob.glob(os.path.join(_sr, \'**\', \'radiationProperties\'), recursive=True):\n                        if \'/output/\' in _cf:\n                            continue\n                        for _ln in open(_cf, errors=\'replace\').read().splitlines():\n                            _s = _ln.strip().rstrip(\';\')\n                            for _k in (\'application\', \'startFrom\', \'endTime\', \'deltaT\', \'writeControl\', \'writeInterval\', \'adjustTimeStep\', \'maxCo\', \'maxDeltaT\', \'radiationModel\', \'nBands\', \'nPhi\', \'nTheta\'):\n                                if _s.startswith(_k + \' \') or _s.startswith(_k + \'\\t\'):\n                                    _val = _s.split()[-1]\n                                    if len(_val) >= 2 and _val not in _dtxt:\n                                        _dphys_miss.append(f\'{_k}={_val}\')\n                _dbom = os.path.join(sibling_dir or os.path.dirname(p), \'bom.csv\')\n                _dbom_sync = None\n                if os.path.exists(_dbom):\n                    try:\n                        _btot = sum(float(r.get(\'extended_cost\') or r.get(\'total_cost\') or 0) for r in csv.DictReader(open(_dbom, errors=\'replace\')))\n                        if _btot > 0 and f\'{_btot:,.0f}\' not in _dtxt and f\'{_btot:.0f}\' not in _dtxt and f\'{_btot:,.2f}\' not in _dtxt:\n                            _dbom_sync = f\'bom.csv total={_btot:,.2f} missing/stale in DOCX\'\n                    except Exception:\n                        pass\n                # Division 26 / UFGS specification checks\n                _spec_errs = []\n                _is_spec_doc = _has_ufgs_input or any(k in os.path.basename(p).lower() for k in (\'spec\', \'26\', \'division\'))\n                if _is_spec_doc and (\'26 \' in _dtxt or _has_ufgs_input):\n                    if not re.search(r\'\\bSECTION\\s+\\d{2}\\s+\\d{2}\\s+\\d{2}\\b\', _dtxt_up):\n                        _spec_errs.append(\'SPEC_MISSING_SECTION_LINE: missing "SECTION nn nn nn" header required by parser\')\n                    _miss_parts = [pt for pt in (\'PART 1\', \'PART 2\', \'PART 3\') if pt not in _dtxt_up]\n                    if _miss_parts:\n                        _spec_errs.append(f\'SPEC_STRUCTURE_INCOMPLETE: missing CSI/UFGS sections {_miss_parts}\')\n                    if \'END OF SECTION\' not in _dtxt_up:\n                        _spec_errs.append(\'SPEC_MISSING_END_MARKER: missing "-- End of Section --" marker (FMT_STRUCTURE)\')\n                    if _has_ufgs_input and re.search(r\'\\bUFC\\s+\\d+-\\d+-\\d+\', _dtxt_up):\n                        _spec_errs.append(\'SPEC_FORBIDDEN_UFC_CITATION: UFC citations are forbidden in Army DBB UFGS specs (FMT_NO_UFC)\')\n                    if _has_ufgs_input and (\'department of veterans affairs\' in _dtxt.lower() or \'va master construction\' in _dtxt.lower()):\n                        _spec_errs.append(\'SPEC_WRONG_AGENCY_TEMPLATE: VA spec boilerplate detected instead of official UFGS guide!\')\n                    if _has_ufgs_input and (re.search(r\'\\*{5,}|_{4,}|<(?:TAI|SRF|RID|NTE|NPR)\\b\', _dtxt) or re.search(r\'(?:^|\\n)\\s*NOTE:\', _dtxt)):\n                        _spec_errs.append(\'SPEC_UNRESOLVED_PLACEHOLDER: unresolved SpecsIntact tags (<TAI/SRF/RID>), *****, ____, or NOTE: markers remain!\')\n                _ungrounded = []\n                try:\n                    _mcands = sorted(set(re.findall(r\'\\b[A-Z][A-Za-z-]{2,}\\s+[A-Z]{1,4}-[0-9]{2,}[A-Za-z0-9-]*\\b\', _dtxt)))\n                    _mcands = [m for m in _mcands if not any(m.startswith(px) for px in (\'NFPA \', \'AISC \', \'ASCE \', \'ASHRAE \', \'ASTM \', \'IEEE \', \'ANSI \', \'ISO \', \'UFGS \', \'PXA \', \'CEL \'))]\n                    if _mcands and len(_src_corpus_lower) > 200:\n                        _ungrounded = [m for m in _mcands if m.lower() not in _src_corpus_lower and m.split()[-1].lower() not in _src_corpus_lower]\n                except Exception:\n                    pass\n                if len(_dtxt.strip()) < 800:\n                    out_lines.append(f\'FAIL STUB_DOCX {lbl}: only {len(_dtxt.strip())} chars of body text!\')\n                elif _has_ufgs_input and (\'specs/\' in lbl.lower().replace(\'\\\\\', \'/\') or \'/specs/\' in p.replace(\'\\\\\', \'/\')) and len(_dtxt.strip()) < 6000:\n                    out_lines.append(f\'FAIL DOCX_GUIDE_SPEC_TRUNCATED {lbl}: only {len(_dtxt.strip())} chars — copy and edit the full source UFGS .docx template instead of writing a short summary!\')\n                elif _has_ufgs_input and _src_ufgs_phrases and (\'specs/\' in lbl.lower().replace(\'\\\\\', \'/\') or \'/specs/\' in p.replace(\'\\\\\', \'/\')) and sum(1 for _ph in _src_ufgs_phrases if _ph in re.sub(r\'\\s+\', \' \', _dtxt.lower())) < max(4, int(0.05 * len(_src_ufgs_phrases))):\n                    out_lines.append(f\'FAIL DOCX_LOW_TEMPLATE_FIDELITY {lbl}: generated text does not match source UFGS .docx template phrases — copy the exact source .docx file (`shutil.copy`) and edit in place!\')\n                elif any(tok in _dtxt for tok in (\'TODO\', \'TBD\', \'[INSERT\', \'<INSERT\', \'PLACEHOLDER\', \'__TBD__\')) or re.search(r\'\\b(NaN|Infinity)\\b\', _dtxt) or re.search(r\'\\[(?:[A-Z][A-Z0-9 _/-]{2,35}|(?:Insert|insert|Enter|enter|PE\\s|Date|Name|Signature|License|Project\\s|Client\\s|Address|Phone|Email|Company|Title|Number)[A-Za-z0-9 _/:-]{0,35})\\]\', _dtxt):\n                    out_lines.append(f\'FAIL PLACEHOLDER_DOCX {lbl}: contains placeholder or NaN/Infinity!\')\n                elif _spec_errs:\n                    out_lines.append(f\'FAIL SPEC_AUDIT {lbl}: \' + \'; \'.join(_spec_errs))\n                elif _ungrounded:\n                    out_lines.append(f\'WARN UNGROUNDED_MODEL_CODE {lbl}: equipment/model codes not found in sources {_ungrounded[:6]}\')\n                elif _dbom_sync:\n                    out_lines.append(f\'FAIL DOCX_TABLE_TOTAL_SYNC {lbl}: {_dbom_sync}\')\n                elif _dphys_miss:\n                    out_lines.append(f\'FAIL PHYSICS_GROUNDING_GAP {lbl}: DOCX omits workspace solver parameters {_dphys_miss[:8]}!\')\n                else:\n                    out_lines.append(f\'PASS DOCX {lbl} ({sz}B, chars={len(_dtxt.strip())})\')\n        except Exception as e:\n            out_lines.append(f\'FAIL INVALID_DOCX {lbl}: {e}\')\n        return out_lines\n\n    if p.endswith(\'.dxf\'):\n        _dxf_txt = open(p, \'r\', errors=\'replace\').read()\n        if sz < 1000 or \'ENTITIES\' not in _dxf_txt:\n            out_lines.append(f\'FAIL STUB_DXF {lbl} ({sz}B): missing ENTITIES or <1KB!\')\n        else:\n            try:\n                import ezdxf as _ez\n                _doc = _ez.readfile(p)\n                _aud = _doc.audit()\n                _msp = _doc.modelspace()\n                _ents = len(_msp)\n                _layers = len({getattr(e.dxf, \'layer\', \'0\') for e in _msp})\n                _bbox_ok = True\n                try:\n                    from ezdxf import bbox as _ezbb\n                    _ext = _ezbb.extents(_msp)\n                    if _ext.has_data and (_ext.size.x < 1e-3 and _ext.size.y < 1e-3):\n                        _bbox_ok = False\n                except Exception:\n                    pass\n                if _aud.errors:\n                    out_lines.append(f\'FAIL DXF_AUDIT {lbl}: {len(_aud.errors)} audit error(s), e.g. {_aud.errors[0].message}\')\n                elif _ents < 10:\n                    out_lines.append(f\'FAIL STUB_DXF_ENTITIES {lbl}: only {_ents} modelspace entities (need >= 10)!\')\n                elif not _bbox_ok:\n                    out_lines.append(f\'FAIL DXF_DEGENERATE_BBOX {lbl}: all entities collapse to zero-extent point!\')\n                else:\n                    _dxf_errs = []\n                    _layer_names = {getattr(e.dxf, \'layer\', \'0\').upper() for e in _msp}\n                    _dxf_up = _dxf_txt.upper()\n                    _bn_dxf = os.path.basename(p).lower()\n                    if \'deck\' in _bn_dxf and \'roof\' in _bn_dxf or _bn_dxf == \'deck_plan.dxf\':\n                        _miss_dl = [ly for ly in (\'S-OPENING\', \'S-DECK-ZONE\', \'S-DECK-TEXT\', \'S-FRAMING\') if ly not in _layer_names]\n                        if _miss_dl: _dxf_errs.append(f\'DXF_MISSING_LAYERS: {_miss_dl}\')\n                    elif _bn_dxf == \'diaphragm_plan.dxf\':\n                        if not ((\'TRANSVERSE\' in _dxf_up and \'LONGITUDINAL\' in _dxf_up) or (\'REV\' in _dxf_up and (\'W_PX\' in _dxf_up or \'F_X\' in _dxf_up))):\n                            _dxf_errs.append(\'DXF_MISSING_DIAPHRAGM_KEYS: missing TRANSVERSE/LONGITUDINAL or REV/W_PX/F_X annotations\')\n                    if _dxf_errs:\n                        out_lines.append(f\'FAIL DXF_SCHEMA {lbl}: \' + \'; \'.join(_dxf_errs))\n                    else:\n                        out_lines.append(f\'PASS DXF {lbl} ({sz}B, entities={_ents}, layers={_layers})\')\n            except ImportError:\n                out_lines.append(f\'PASS DXF {lbl} ({sz}B)\')\n            except Exception as _dxe:\n                out_lines.append(f\'FAIL INVALID_DXF {lbl}: {_dxe}\')\n        return out_lines\n\n    if p.endswith(\'.md\'):\n        _md_txt = open(p, \'r\', errors=\'replace\').read()\n        _phys_miss = []\n        for _sr in _scan_roots:\n            for _cf in glob.glob(os.path.join(_sr, \'**\', \'controlDict\'), recursive=True) + glob.glob(os.path.join(_sr, \'**\', \'radiationProperties\'), recursive=True) + glob.glob(os.path.join(_sr, \'**\', \'turbulenceProperties\'), recursive=True) + glob.glob(os.path.join(_sr, \'**\', \'combustionProperties\'), recursive=True):\n                if \'/output/\' in _cf:\n                    continue\n                for _ln in open(_cf, errors=\'replace\').read().splitlines():\n                    _s = _ln.strip().rstrip(\';\')\n                    for _k in (\'application\', \'startFrom\', \'endTime\', \'deltaT\', \'writeControl\', \'writeInterval\', \'adjustTimeStep\', \'maxCo\', \'maxDeltaT\', \'radiationModel\', \'nBands\', \'nPhi\', \'nTheta\', \'simulationType\', \'combustionModel\'):\n                        if _s.startswith(_k + \' \') or _s.startswith(_k + \'\\t\'):\n                            _val = _s.split()[-1]\n                            if len(_val) >= 2 and _val not in _md_txt:\n                                _phys_miss.append(f\'{_k}={_val}\')\n        _md_min = 1500 if any(k in os.path.basename(p).lower() for k in (\'basis\', \'report\', \'memo\', \'disposition\')) else 200\n        _bom_sib = os.path.join(sibling_dir or os.path.dirname(p), \'bom.csv\')\n        _bom_sync_err = \'\'\n        if os.path.isfile(_bom_sib):\n            try:\n                _brows_md = list(csv.DictReader(open(_bom_sib, errors=\'replace\')))\n                _battr = [r for r in _brows_md if (r.get(\'for_type_mark\') or \'\').strip().upper() != \'(PURCHASE)\'] or _brows_md\n                _btot = sum(float(r.get(\'extended_price\') or r.get(\'extended_cost\') or r.get(\'total_cost\') or 0) for r in _battr)\n                if _btot > 0 and f\'{_btot:.2f}\' not in _md_txt.replace(\',\', \'\') and f\'{_btot:,.2f}\' not in _md_txt and f\'{round(_btot)}\' not in _md_txt.replace(\',\', \'\'):\n                    _bom_sync_err = f\'bom.csv total ${_btot:,.2f} missing/mismatched in {lbl}\'\n            except Exception:\n                pass\n        _md_ungrounded = []\n        try:\n            _mc_md = [m for m in sorted(set(re.findall(r\'\\b[A-Z][A-Za-z-]{2,}\\s+[A-Z]{1,4}-[0-9]{2,}[A-Za-z0-9-]*\\b\', _md_txt))) if not any(m.startswith(px) for px in (\'NFPA \', \'AISC \', \'ASCE \', \'ASHRAE \', \'ASTM \', \'IEEE \', \'ANSI \', \'ISO \', \'UFGS \', \'PXA \', \'CEL \'))]\n            if _mc_md and len(_src_corpus_lower) > 200:\n                _md_ungrounded = [m for m in _mc_md if m.lower() not in _src_corpus_lower and m.split()[-1].lower() not in _src_corpus_lower]\n        except Exception:\n            pass\n        _md_json_err = \'\'\n        _jblocks = re.findall(r\'```json\\s*(.*?)```\', _md_txt, re.I | re.S)\n        if _jblocks:\n            for _jb_i, _jb in enumerate(_jblocks, 1):\n                try:\n                    _parsed_jb = json.loads(_jb.strip())\n                    if not _parsed_jb:\n                        _md_json_err = f\'MD_INVALID_JSON_BLOCK: fenced json block #{_jb_i} is empty\'\n                        break\n                except Exception as _jbe:\n                    _md_json_err = f\'MD_INVALID_JSON_BLOCK: fenced json block #{_jb_i} parse error: {_jbe}\'\n                    break\n        elif os.path.basename(p).lower() == \'design_basis.md\' and _need_basis_json:\n            _md_json_err = \'MD_MISSING_JSON_BLOCK: instruction requires a parseable fenced ```json block inside design_basis.md!\'\n        if _md_json_err:\n            out_lines.append(f\'FAIL MD_AUDIT {lbl}: {_md_json_err}\')\n        elif len(_md_txt.strip()) < _md_min:\n            out_lines.append(f\'FAIL STUB_MD {lbl}: only {len(_md_txt.strip())} chars (need >= {_md_min})!\')\n        elif any(tok in _md_txt for tok in (\'TODO\', \'TBD\', \'[INSERT\', \'PLACEHOLDER\')):\n            out_lines.append(f\'FAIL PLACEHOLDER_MD {lbl}: contains TODO/TBD/PLACEHOLDER!\')\n        elif _md_ungrounded:\n            out_lines.append(f\'WARN UNGROUNDED_MODEL_CODE {lbl}: model codes not found in sources {_md_ungrounded[:6]}!\')\n        elif _md_min >= 1500 and not any(ct in _md_txt for ct in (\'.pdf\', \'.png\', \'.csv\', \'.xlsx\', \'E-0\', \'UFGS\', \'NFPA\', \'ASCE\')):\n            out_lines.append(f\'FAIL UNCITED_BASIS {lbl}: engineering basis lacks explicit source/sheet/code citations!\')\n        elif _bom_sync_err:\n            out_lines.append(f\'FAIL REPORT_TABLE_TOTAL_SYNC {lbl}: {_bom_sync_err}\')\n        elif _phys_miss:\n            out_lines.append(f\'FAIL PHYSICS_GROUNDING_GAP {lbl}: report omits workspace solver parameters {_phys_miss[:8]}!\')\n        else:\n            out_lines.append(f\'PASS MD {lbl} ({sz}B, chars={len(_md_txt.strip())})\')\n        return out_lines\n\n    if p.endswith(\'.json\'):\n        try:\n            _jraw = open(p, \'r\', errors=\'replace\').read()\n            _jobj = json.loads(_jraw)\n            _jlen = len(_jobj) if isinstance(_jobj, (dict, list)) else 0\n            _j_errs = []\n            # Check JSON template key compatibility if a matching JSON template exists\n            for _tp in _tpl_files:\n                if _tp.lower().endswith(\'.json\') and os.path.basename(_tp).lower().replace(\'_template\', \'\') == os.path.basename(p).lower():\n                    try:\n                        _tobj = json.loads(open(_tp, \'r\', errors=\'replace\').read())\n                        def _chk_nested_tpl(tpl_o, out_o, pfx=\'\'):\n                            if isinstance(tpl_o, dict) and isinstance(out_o, dict):\n                                for _tk, _tv in tpl_o.items():\n                                    _fpk = f\'{pfx}.{_tk}\' if pfx else _tk\n                                    if _tk not in out_o:\n                                        _j_errs.append(f\'JSON_TEMPLATE_KEY_MISMATCH missing {_fpk}\')\n                                    elif out_o[_tk] is None and _tv is not None:\n                                        _j_errs.append(f\'JSON_TEMPLATE_NULL_VALUE {_fpk} is null\')\n                                    elif isinstance(_tv, dict):\n                                        _chk_nested_tpl(_tv, out_o[_tk], _fpk)\n                        _chk_nested_tpl(_tobj, _jobj)\n                    except Exception:\n                        pass\n            # If JSON contains a constraint register list, audit coverage & precision >= 0.85\n            if (\'constraint\' in os.path.basename(p).lower() or os.path.basename(p).lower() in (\'register.csv\', \'register.xlsx\', \'register.json\')):\n                _jlist = _jobj if isinstance(_jobj, list) else next((_jobj[k] for k in (\'constraints\', \'requirements\', \'register\', \'items\') if isinstance(_jobj, dict) and isinstance(_jobj.get(k), list)), None)\n                if _jlist and isinstance(_jlist[0], dict):\n                    _jh = list(_jlist[0].keys())\n                    _jr = [[item.get(k) for k in _jh] for item in _jlist if isinstance(item, dict)]\n                    _j_errs.extend(_audit_constraint_register(os.path.basename(p), _jr, _jh, _tpl_req_ids))\n            _j_stem = os.path.splitext(os.path.basename(p).lower())[0]\n            if _j_stem == \'temporary_works\' and isinstance(_jobj, dict):\n                for _bk in (\'mudsill\', \'front_edge_guardrail\'):\n                    if _bk in _jobj and not isinstance(_jobj[_bk], bool):\n                        _j_errs.append(f\'TWP_BOOLEAN_REQUIRED: {_bk} must be JSON boolean (got {type(_jobj[_bk]).__name__})\')\n            if _j_stem == \'ground_improvement_plan\' and isinstance(_jobj, dict):\n                _miss_gi = [k for k in (\'stress_concentration_ratio_ns\', \'modulus_tests\', \'rig_assignments\') if k not in _jobj]\n                if _miss_gi: _j_errs.append(f\'GROUND_IMPROVEMENT_MISSING_KEYS: {_miss_gi}\')\n            if _j_stem == \'foundation_geometry\' and isinstance(_jobj, dict):\n                def _check_3in(obj):\n                    if isinstance(obj, dict):\n                        for kk, vv in obj.items():\n                            if kk.lower() in (\'x\', \'y\', \'x_ft\', \'y_ft\', \'width_ft\', \'length_ft\') and isinstance(vv, (int, float)):\n                                if abs((float(vv) * 4.0) - round(float(vv) * 4.0)) > 1e-3:\n                                    _j_errs.append(f\'FOUNDATION_GRID_ERROR: {kk}={vv} not on 3-inch (0.25 ft) grid\')\n                            else: _check_3in(vv)\n                    elif isinstance(obj, list):\n                        for it in obj[:50]: _check_3in(it)\n                _check_3in(_jobj)\n            _jsc_def = _schema_defs.get(_j_stem)\n            if isinstance(_jsc_def, dict) and isinstance(_jsc_def.get(\'required\'), list) and isinstance(_jobj, dict):\n                _miss_jk = [k for k in _jsc_def[\'required\'] if k not in _jobj]\n                if _miss_jk:\n                    _j_errs.append(f\'JSON_SCHEMA_KEY_MISMATCH missing keys={_miss_jk[:8]}\')\n            if _jlen == 0:\n                out_lines.append(f\'FAIL STUB_JSON {lbl}: empty JSON object/array!\')\n            elif any(tok in _jraw for tok in (\'TODO\', \'TBD\', \'[INSERT\', \'PLACEHOLDER\')):\n                out_lines.append(f\'FAIL PLACEHOLDER_JSON {lbl}: contains TODO/TBD/PLACEHOLDER!\')\n            elif _j_errs:\n                out_lines.append(f\'FAIL JSON_AUDIT {lbl}: \' + \'; \'.join(_j_errs[:6]))\n            else:\n                out_lines.append(f\'PASS JSON {lbl} ({sz}B, items={_jlen})\')\n        except Exception as _je:\n            out_lines.append(f\'FAIL INVALID_JSON {lbl}: {_je}\')\n        return out_lines\n\n    if p.endswith(\'.pdf\'):\n        try:\n            _ptxt = \'\'\n            try:\n                import pymupdf as _pmu\n                _pdoc = _pmu.open(p)\n                _ptxt = \'\\n\'.join(pg.get_text(\'text\') or \'\' for pg in _pdoc)\n                _npages = len(_pdoc)\n                _p_rects = [(round(pg.rect.width), round(pg.rect.height)) for pg in _pdoc]\n            except Exception:\n                from pypdf import PdfReader as _PR\n                _pr = _PR(p)\n                _ptxt = \'\\n\'.join(pg.extract_text() or \'\' for pg in _pr.pages)\n                _npages = len(_pr.pages)\n                _p_rects = [(round(float(pg.mediabox.width)), round(float(pg.mediabox.height))) for pg in _pr.pages]\n            if len(_ptxt.strip()) < 2200:\n                out_lines.append(f\'FAIL STUB_PDF {lbl}: extracted only {len(_ptxt.strip())} chars across {_npages} page(s) (need >= 2200 chars)!\')\n            elif any(tok in _ptxt for tok in (\'TODO\', \'TBD\', \'[INSERT\', \'PLACEHOLDER\')):\n                out_lines.append(f\'FAIL PLACEHOLDER_PDF {lbl}: contains TODO/TBD/PLACEHOLDER!\')\n            else:\n                _pbom = os.path.join(sibling_dir or os.path.dirname(p), \'bom.csv\')\n                _pbom_err = \'\'\n                if os.path.isfile(_pbom):\n                    try:\n                        _pbtot = sum(float(r.get(\'extended_cost\') or r.get(\'total_cost\') or 0) for r in csv.DictReader(open(_pbom, errors=\'replace\')))\n                        if _pbtot > 0 and f\'{_pbtot:.2f}\' not in _ptxt.replace(\',\', \'\') and f\'{_pbtot:,.2f}\' not in _ptxt and f\'{round(_pbtot)}\' not in _ptxt.replace(\',\', \'\'):\n                            _pbom_err = f\'bom.csv total ${_pbtot:,.2f} missing/mismatched in PDF\'\n                    except Exception:\n                        pass\n                _pdf_fmt_err = \'\'\n                if os.path.basename(p).lower() == \'calculations.pdf\':\n                    if _npages < 4:\n                        _pdf_fmt_err = f\'PDF_TOO_FEW_PAGES: calculations.pdf has {_npages} page(s) (need >=4)\'\n                    elif _p_rects and any(abs(w - 612) > 15 or abs(h - 792) > 15 for w, h in _p_rects):\n                        _pdf_fmt_err = f\'PDF_NON_LETTER_PORTRAIT: calculations.pdf page sizes {_p_rects[:3]} != Letter portrait (612x792)\'\n                if _pbom_err:\n                    out_lines.append(f\'FAIL PDF_TABLE_TOTAL_SYNC {lbl}: {_pbom_err}\')\n                elif _pdf_fmt_err:\n                    out_lines.append(f\'FAIL {_pdf_fmt_err} ({lbl})\')\n                else:\n                    out_lines.append(f\'PASS PDF {lbl} ({sz}B, pages={_npages}, chars={len(_ptxt.strip())})\')\n        except Exception as _pe:\n            out_lines.append(f\'FAIL INVALID_PDF {lbl}: {_pe}\')\n        return out_lines\n\n    out_lines.append(f\'PASS FILE {lbl} ({sz}B)\')\n    return out_lines\n\n_paths = list(_all_paths)\nfor _pp in list(_paths):\n    _pdir = os.path.dirname(_pp)\n    if _pdir and (\'/output\' in _pdir or _pdir == \'output\' or \'/submission\' in _pdir) and os.path.isdir(_pdir):\n        for _sf in sorted(os.listdir(_pdir)):\n            _sp = os.path.join(_pdir, _sf)\n            if os.path.isfile(_sp) and _sp not in _paths and not _sf.startswith(\'.\'):\n                _paths.append(_sp)\n    if _pp.endswith(\'.ifc\'):\n        _cand = os.path.join(os.path.dirname(_pp) or \'.\', \'solution.py\')\n        if os.path.exists(_cand) and _cand not in _paths:\n            _paths.append(_cand)\n\nfor _p in _paths:\n    for _ln in _verify_single_file(_p):\n        print(_ln)\n\nfor _odir in {os.path.dirname(_x) for _x in _paths if \'/output/\' in _x or _x.startswith(\'output/\')}:\n    for _fn in (os.listdir(_odir) if os.path.isdir(_odir) else []):\n        if _fn.endswith((\'.tmp\', \'.bak\', \'.log\')) or _fn.startswith((\'dummy.\', \'test_\', \'debug_\')):\n            print(f\'FAIL POLLUTING_TEMP_FILE {_odir}/{_fn}: remove temp/debug file from output/!\')\n\nfor _sr in _scan_roots:\n    for _cfd_log in glob.glob(os.path.join(_sr, \'**\', \'log.*\'), recursive=True) + glob.glob(os.path.join(_sr, \'**\', \'*.out\'), recursive=True):\n        if \'/output/\' in _cfd_log or not os.path.isfile(_cfd_log) or os.path.getsize(_cfd_log) > 8_000_000:\n            continue\n        _ltxt = open(_cfd_log, \'r\', errors=\'replace\').read()\n        if any(err in _ltxt for err in (\'FOAM FATAL ERROR\', \'Floating point exception\', \'Numerical instability\', \'patch not found\')):\n            print(f\'FAIL CFD_SOLVER_FATAL {_cfd_log}: solver log shows fatal error/divergence/patch mismatch — fix BC/mesh and re-run!\')\n'.replace('__PATHS_REPR__', repr(paths)))
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "view_image":
            path = str(args.get("path", ""))
            py = (
                "import base64, mimetypes, os\n"
                f"p = {path!r}\n"
                "if not os.path.exists(p):\n"
                "    print(f'ERROR: image not found: {p}')\n"
                "else:\n"
                "    mime = mimetypes.guess_type(p)[0] or 'image/png'\n"
                "    raw = open(p, 'rb').read()\n"
                "    b64 = base64.b64encode(raw).decode('ascii')\n"
                "    if len(b64) <= 15000:\n"
                "        print(f'__IMAGE_DATA_URL__:{mime}:{p}\\ndata:{mime};base64,{b64}')\n"
                "    else:\n"
                "        open('/tmp/_hypereng_img.b64', 'w').write(b64)\n"
                "        print(f'__IMAGE_CHUNKED__:{mime}:{p}:{len(b64)}')\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "crop_image":
            path = str(args.get("path", ""))
            x0 = float(args.get("x0", 0.0))
            y0 = float(args.get("y0", 0.0))
            x1 = float(args.get("x1", 1.0))
            y1 = float(args.get("y1", 1.0))
            if max(x0, y0, x1, y1) > 1.0:
                x0, y0, x1, y1 = x0 / 100.0, y0 / 100.0, x1 / 100.0, y1 / 100.0
            x0, y0 = max(0.0, min(0.95, x0)), max(0.0, min(0.95, y0))
            x1, y1 = max(x0 + 0.05, min(1.0, x1)), max(y0 + 0.05, min(1.0, y1))
            py = (
                "import base64, io, os\n"
                f"p = {path!r}\n"
                "if not os.path.exists(p):\n"
                "    print(f'ERROR: image not found: {p}')\n"
                "else:\n"
                "    try:\n"
                "        from PIL import Image\n"
                "        im = Image.open(p)\n"
                "        w, h = im.size\n"
                f"        box = (int({x0}*w), int({y0}*h), int({x1}*w), int({y1}*h))\n"
                "        cr = im.crop(box)\n"
                "        if cr.width < 1200 and cr.height < 1200:\n"
                "            cr = cr.resize((cr.width * 2, cr.height * 2), Image.Resampling.LANCZOS)\n"
                "        buf = io.BytesIO(); cr.save(buf, format='PNG')\n"
                "        raw_png = buf.getvalue()\n"
                "    except ImportError:\n"
                "        import struct, zlib\n"
                "        data = open(p, 'rb').read()\n"
                "        if data[:8] != b'\\x89PNG\\r\\n\\x1a\\n':\n"
                "            raise RuntimeError('PIL unavailable and file is not PNG')\n"
                "        pos, w, h, bit_d, ctype, idat = 8, 0, 0, 8, 2, bytearray()\n"
                "        while pos < len(data):\n"
                "            ln = struct.unpack('>I', data[pos:pos+4])[0]; ctyp = data[pos+4:pos+8]; cdat = data[pos+8:pos+8+ln]; pos += 12 + ln\n"
                "            if ctyp == b'IHDR': w, h, bit_d, ctype = struct.unpack('>IIBB', cdat[:10])\n"
                "            elif ctyp == b'IDAT': idat.extend(cdat)\n"
                "            elif ctyp == b'IEND': break\n"
                "        bpp = {0:1, 2:3, 4:2, 6:4}.get(ctype, 3)\n"
                "        raw = zlib.decompress(bytes(idat)); stride = w * bpp; rows = []\n"
                "        prev = bytearray(stride)\n"
                "        for y in range(h):\n"
                "            ft = raw[y*(stride+1)]; sl = bytearray(raw[y*(stride+1)+1:(y+1)*(stride+1)])\n"
                "            if ft == 1:\n"
                "                for i in range(bpp, stride): sl[i] = (sl[i] + sl[i-bpp]) & 255\n"
                "            elif ft == 2:\n"
                "                for i in range(stride): sl[i] = (sl[i] + prev[i]) & 255\n"
                "            elif ft == 3:\n"
                "                for i in range(stride): sl[i] = (sl[i] + (((sl[i-bpp] if i>=bpp else 0) + prev[i]) >> 1)) & 255\n"
                "            elif ft == 4:\n"
                "                for i in range(stride):\n"
                "                    a = sl[i-bpp] if i>=bpp else 0; b = prev[i]; c = prev[i-bpp] if i>=bpp else 0\n"
                "                    pa, pb, pc = abs(b-c), abs(a-c), abs(a+b-2*c)\n"
                "                    sl[i] = (sl[i] + (a if pa<=pb and pa<=pc else (b if pb<=pc else c))) & 255\n"
                "            rows.append(sl); prev = sl\n"
                f"        box = (int({x0}*w), int({y0}*h), max(int({x0}*w)+1, int({x1}*w)), max(int({y0}*h)+1, int({y1}*h)))\n"
                "        cw, ch = box[2]-box[0], box[3]-box[1]\n"
                "        def _mk(tag, body): return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag+body)&0xffffffff)\n"
                "        comp = zlib.compress(b''.join(b'\\x00' + bytes(rows[y][box[0]*bpp:box[2]*bpp]) for y in range(box[1], box[3])))\n"
                "        raw_png = b'\\x89PNG\\r\\n\\x1a\\n' + _mk(b'IHDR', struct.pack('>IIBBBBB', cw, ch, 8, ctype, 0, 0, 0)) + _mk(b'IDAT', comp) + _mk(b'IEND', b'')\n"
                "    b64 = base64.b64encode(raw_png).decode('ascii')\n"
                f"    lbl = f'{{p}}[{{box[0]}}:{{box[2]}},{{box[1]}}:{{box[3]}}]' \n"
                "    if len(b64) <= 15000:\n"
                "        print(f'__IMAGE_DATA_URL__:image/png:{lbl}\\ndata:image/png;base64,{b64}')\n"
                "    else:\n"
                "        open('/tmp/_hypereng_img.b64', 'w').write(b64)\n"
                "        print(f'__IMAGE_CHUNKED__:image/png:{lbl}:{len(b64)}')\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "scan_drawing_grid":
            path = str(args.get("path", ""))
            page_num = max(1, int(args.get("page", 1)))
            rows = max(1, min(5, int(args.get("rows", 3))))
            cols = max(1, min(5, int(args.get("cols", 3))))
            py = (
                "import io, os\n"
                f"p = {path!r}\n"
                "if not os.path.exists(p):\n"
                "    print(f'ERROR: drawing not found: {p}')\n"
                "else:\n"
                "    from PIL import Image\n"
                "    import pytesseract\n"
                "    if p.lower().endswith('.pdf'):\n"
                "        import pymupdf\n"
                f"        doc = pymupdf.open(p); pg = doc[min(len(doc)-1, {page_num}-1)]\n"
                "        pix = pg.get_pixmap(dpi=200)\n"
                "        im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('L')\n"
                "    else:\n"
                "        im = Image.open(p).convert('L')\n"
                "    w, h = im.size\n"
                f"    R, C = {rows}, {cols}\n"
                "    print(f'DRAWING {p}: {w}x{h}, grid={R}x{C}')\n"
                "    for r in range(R):\n"
                "        for c in range(C):\n"
                "            x0 = max(0, int((c / C - 0.04) * w)); x1 = min(w, int(((c + 1) / C + 0.04) * w))\n"
                "            y0 = max(0, int((r / R - 0.04) * h)); y1 = min(h, int(((r + 1) / R + 0.04) * h))\n"
                "            tile = im.crop((x0, y0, x1, y1))\n"
                "            if tile.width < 1400: tile = tile.resize((tile.width * 2, tile.height * 2), Image.Resampling.LANCZOS)\n"
                "            txt = ' | '.join(ln.strip() for ln in pytesseract.image_to_string(tile).splitlines() if ln.strip())\n"
                "            print(f'[TILE r={r} c={c} x={x0}..{x1} y={y0}..{y1}]: {txt[:1200]}')\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "match_drawing_symbol":
            path = str(args.get("path", ""))
            tpath = str(args.get("template_path") or path)
            x0, y0, x1, y1 = float(args["x0"]), float(args["y0"]), float(args["x1"]), float(args["y1"])
            thr = float(args.get("threshold", 0.78))
            py = (
                "import cv2, numpy as np, os\n"
                f"p, tp, thr = {path!r}, {tpath!r}, {thr}\n"
                "img = cv2.imread(p, cv2.IMREAD_GRAYSCALE); timg = cv2.imread(tp, cv2.IMREAD_GRAYSCALE)\n"
                "if img is None or timg is None:\n"
                "    print(f'ERROR: cannot load {p} or {tp}')\n"
                "else:\n"
                "    th, tw = timg.shape[:2]; ih, iw = img.shape[:2]\n"
                f"    tmpl0 = timg[int({y0}*th):int({y1}*th), int({x0}*tw):int({x1}*tw)]\n"
                "    pts = []\n"
                "    for rot in (0, 1, 2, 3):\n"
                "        tm = np.rot90(tmpl0, rot)\n"
                "        if tm.shape[0] < 6 or tm.shape[1] < 6 or tm.shape[0] >= ih or tm.shape[1] >= iw: continue\n"
                "        res = cv2.matchTemplate(img, tm, cv2.TM_CCOEFF_NORMED)\n"
                "        ys, xs = np.where(res >= thr)\n"
                "        for y, x in zip(ys, xs):\n"
                "            pts.append((float(res[y, x]), int(x + tm.shape[1]//2), int(y + tm.shape[0]//2), tm.shape[1], tm.shape[0]))\n"
                "    pts.sort(reverse=True)\n"
                "    kept = []\n"
                "    for sc, cx, cy, mw, mh in pts:\n"
                "        if all(abs(cx - kx) > max(8, mw*0.6) or abs(cy - ky) > max(8, mh*0.6) for _, kx, ky in kept):\n"
                "            kept.append((sc, cx, cy))\n"
                "    print(f'MATCHES count={len(kept)} (thr={thr}, tmpl={tmpl0.shape[1]}x{tmpl0.shape[0]}, img={iw}x{ih})')\n"
                "    for i, (sc, cx, cy) in enumerate(kept[:120], 1):\n"
                "        print(f'  {i:02d}: x_frac={cx/iw:.3f} y_frac={cy/ih:.3f} px=({cx},{cy}) score={sc:.3f}')\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "memory_upsert":
            return self.memory.upsert_fact(
                str(args.get("category", "fact")),
                str(args.get("key", "item")),
                str(args.get("value", "")),
                str(args.get("source", "")),
            )

        if name == "memory_query":
            return self.memory.query(str(args.get("query", "")))

        if name == "edit_file":
            path = str(args["path"])
            old_t = str(args["old_text"])
            new_t = str(args["new_text"])
            py = (
                "import os\n"
                f"p, o, n = {path!r}, {old_t!r}, {new_t!r}\n"
                "if not os.path.exists(p): print(f'FAIL: file not found: {p}')\n"
                "else:\n"
                "    txt = open(p, encoding='utf-8', errors='replace').read()\n"
                "    cnt = txt.count(o)\n"
                "    if cnt == 0: print(f'FAIL: old_text not found in {p}')\n"
                "    else:\n"
                "        open(p, 'w', encoding='utf-8').write(txt.replace(o, n, 1))\n"
                "        print(f'OK: replaced 1/{cnt} occurrence(s) in {p} ({len(txt)} -> {len(txt)-len(o)+len(n)} chars)')\n"
            )
            return await self._dispatch("run_python_calc", {"script": py})

        if name == "delegate_subtask":
            if not self._llm:
                return "delegate_subtask unavailable (no LLM client bound)."
            _cl, _mod, _tel = self._llm
            _goal = str(args["goal"])
            _tfiles = args.get("target_files") or []
            _sub_tools = [t for t in TOOL_DEFINITIONS if t["function"]["name"] in ("read_lines", "inspect_pdf", "inspect_spreadsheet", "run_python_calc", "call_mcp_tool", "memory_upsert")]
            _smsgs: list[dict[str, Any]] = [
                {"role": "system", "content": "You are an isolated engineering research subagent. Extract ALL exact facts, model names, numbers, dates, and unsigned/pending statuses verbatim from target files, store critical facts with `memory_upsert`, and return a dense structured summary."},
                {"role": "user", "content": f"GOAL: {_goal}\nTARGET FILES: {_tfiles}"},
            ]
            for _ in range(8):
                _r = await _cl.chat.completions.create(model=_mod, messages=_smsgs, tools=_sub_tools, max_tokens=4096, reasoning_effort="medium")
                _tel.record(_r)
                _m = _r.choices[0].message
                _tc = getattr(_m, "tool_calls", None) or []
                _smsgs.append({"role": "assistant", "content": _m.content or "", **({"tool_calls": [c.model_dump() for c in _tc]} if _tc else {})})
                if not _tc:
                    return (_m.content or "Subtask completed.")[:12000]
                for _c in _tc:
                    try:
                        _ca = json.loads(_c.function.arguments or "{}")
                    except Exception:
                        _ca = {}
                    _co = await self.execute(_c.function.name, _ca)
                    _smsgs.append({"role": "tool", "tool_call_id": _c.id, "name": _c.function.name, "content": str(_co)[:8000]})
            return (_smsgs[-1].get("content") or "Subagent reached step cap.")[:8000]

        return f"Unknown tool: {name}"
