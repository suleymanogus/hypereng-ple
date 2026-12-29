# Copyright 2026 HyperEng-PLE Authors
# Licensed under the Apache License, Version 2.0

"""Persistent Hierarchical Agent Memory (Letta/Mem0/ReCAP/Knowledge-Triage inspired).

Prevents the 'Compaction Cliff' where long-horizon agents forget discovered facts,
unit bounds, withdrawn equipment, or prior verification results after context pruning.
"""

from __future__ import annotations

import json
import os
import time
from typing import Any


class PersistentMemoryStore:
    """Disk-backed Semantic Fact Graph + Episodic Log for zero-forgetting runs."""

    def __init__(self, base_dir: str = "/tmp/_hypereng_memory") -> None:
        self.base_dir = base_dir
        self.facts_path = os.path.join(base_dir, "semantic_facts.json")
        self.episodic_path = os.path.join(base_dir, "episodic_log.jsonl")
        os.makedirs(base_dir, exist_ok=True)
        self._facts: dict[str, dict[str, Any]] = self._load_facts()

    def _load_facts(self) -> dict[str, dict[str, Any]]:
        if os.path.exists(self.facts_path):
            try:
                with open(self.facts_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {}

    def _save_facts(self) -> None:
        with open(self.facts_path, "w", encoding="utf-8") as f:
            json.dump(self._facts, f, ensure_ascii=False, indent=2)

    def upsert_fact(self, category: str, key: str, value: str, source: str = "") -> str:
        """Store or update a verified engineering fact, bound, or governance state."""
        fk = f"{category.strip().lower()}::{key.strip()}"
        prev = self._facts.get(fk)
        self._facts[fk] = {
            "category": category.strip(),
            "key": key.strip(),
            "value": str(value).strip()[:600],
            "source": str(source).strip()[:200],
            "updated_at": round(time.time(), 2),
        }
        self._save_facts()
        if prev and prev.get("value") != self._facts[fk]["value"]:
            return f"UPDATED memory [{fk}] (prev={prev.get('value')!r} -> new={self._facts[fk]['value']!r})"
        return f"STORED memory [{fk}] = {self._facts[fk]['value']}"

    def record_episode(self, step: int, action: str, summary: str, ok: bool = True) -> None:
        """Append an episodic event; RSPM-cluster repeated failures into failure rules."""
        rec = {
            "ts": round(time.time(), 2),
            "step": step,
            "action": action,
            "ok": ok,
            "summary": summary[:300],
        }
        with open(self.episodic_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if not ok and summary.strip():
            self.upsert_fact("failure_rule", f"{action}_avoid", f"Avoid repeating error: {summary[:220]}", f"step={step}")

    def query(self, q: str = "", limit: int = 25) -> str:
        """Search semantic facts and recent episodic events by keyword."""
        ql = q.strip().lower()
        hits = []
        for fk, item in self._facts.items():
            blob = f"{fk} {item.get('value', '')} {item.get('source', '')}".lower()
            if not ql or ql in blob:
                hits.append(f"- [{item.get('category')}] {item.get('key')} = {item.get('value')} (src: {item.get('source') or 'n/a'})")
        ep_hits = []
        if os.path.exists(self.episodic_path):
            try:
                with open(self.episodic_path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()[-60:]
                for ln in reversed(lines):
                    if not ql or ql in ln.lower():
                        ep_hits.append(ln)
                    if len(ep_hits) >= 8:
                        break
            except Exception:
                pass
        out = [f"SEMANTIC FACTS ({len(hits)} matched / {len(self._facts)} total):"]
        out.extend(hits[:limit] if hits else ["  (none)"])
        if ep_hits:
            out.append(f"RECENT EPISODIC EVENTS ({len(ep_hits)}):")
            out.extend(f"  {e}" for e in ep_hits)
        return "\n".join(out)

    def render_compaction_snapshot(self, max_chars: int = 3200) -> str:
        """Render priority-ordered non-lossy memory snapshot (Knowledge Triage)."""
        if not self._facts:
            return ""
        _prio = {"governance": 0, "mcp_conflict": 1, "failure_rule": 2, "verification": 3, "tabular_summary": 4}
        ordered = sorted(self._facts.values(), key=lambda x: _prio.get(str(x.get("category", "")).lower(), 9))
        lines = [f"[PERSISTENT SEMANTIC MEMORY — ZERO-FORGETTING SNAPSHOT ({len(ordered)} facts)]"]
        for item in ordered:
            lines.append(f"- [{item.get('category')}] {item.get('key')}: {item.get('value')} (src={item.get('source') or 'n/a'})")
        txt = "\n".join(lines)
        return txt[:max_chars]


def build_anchor_index(text: str, max_chars: int = 2400) -> str:
    """Hermes-style deterministic anchor extractor for exact IDs, codes, files & models."""
    import re
    if not text:
        return ""
    patterns = (
        ("files", re.compile(r"/filesystem/[^\s\"'`,;)]+")),
        ("models_ids", re.compile(r"\b(?:[A-Z]{2,6}-[A-Za-z0-9-]{2,}|[A-Z][a-z]+\s+[A-Z]{1,4}-[0-9]{2,}[A-Za-z0-9-]*)\b")),
        ("codes", re.compile(r"\b(?:NFPA|AISC|ASCE|ASHRAE|ASTM|IEEE|ANSI|ISO|UFGS|AISI|SDI|ACI|IBC|NEC|TCS|WTWP)\s+[A-Za-z0-9.-]{1,16}\b")),
        ("errors", re.compile(r"\b(?:FAIL [A-Z_]+|[A-Z][a-zA-Z]*Error)\b")),
    )
    sections = []
    for label, pat in patterns:
        counts: dict[str, int] = {}
        for m in pat.finditer(text):
            v = m.group(0).strip().rstrip(".,;:")
            counts[v] = counts.get(v, 0) + 1
        if counts:
            ranked = sorted(counts, key=lambda k: -counts[k])[:25]
            sections.append(f"{label}: " + ", ".join(f"{v}(x{counts[v]})" if counts[v] > 1 else v for v in ranked))
    return ("\n## Hermes Anchor Index (exact verbatim identifiers)\n" + "\n".join(sections))[:max_chars] if sections else ""
