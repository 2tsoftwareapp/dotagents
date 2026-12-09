#!/usr/bin/env python3
"""Unit tests for validate-memory.py."""

from __future__ import annotations

from datetime import date
import tempfile
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from importlib.machinery import SourceFileLoader

mod = SourceFileLoader("validate_memory", str(Path(__file__).resolve().parent / "validate-memory.py")).load_module()


def test_valid_entry() -> None:
    valid_content = """---
schema_version: 1
id: "MEM-20261024-sqlite-wal-locking"
title: "SQLite WAL mode avoids busy lock on concurrent reads"
type: bugfix
scope: project
status: active
created: "2026-10-24"
updated: "2026-10-24"
verified_on: "2026-10-24"
confidence: high
tags: [sqlite, concurrency, wal]
applies_to:
  repo: "any"
  stack: "sqlite"
  versions: ">=3.7.0"
sources:
  - "crates/infra/sqlite.rs"
related: []
supersedes: null
---

# Summary
Details...
"""
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "2026-10-24-bugfix-sqlite-wal-locking.md"
        f.write_text(valid_content, encoding="utf-8")
        errs = mod.validate_file(f)
        assert errs == [], f"Unexpected errors: {errs}"


def test_missing_fields_and_invalid_enum() -> None:
    invalid_content = """---
schema_version: 1
id: "MEM-test"
type: invalid_type
status: in_progress
created: "not-a-date"
---
"""
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / "bad-name.md"
        f.write_text(invalid_content, encoding="utf-8")
        errs = mod.validate_file(f)
        assert any("Filename" in e for e in errs)
        assert any("Missing required frontmatter field" in e for e in errs)
        assert any("Invalid 'type' value" in e for e in errs)
        assert any("Invalid 'status' value" in e for e in errs)
        assert any("created" in e for e in errs)


def test_staleness_ttl() -> None:
    base = """---
schema_version: 1
id: "MEM-20260101-stale-check"
title: "Old entry"
type: pattern
scope: project
status: {status}
created: "2026-01-01"
updated: "2026-01-01"
verified_on: "{verified_on}"
confidence: high
tags: [test]
applies_to: any
sources: [README.md]
related: []
supersedes: null
---
"""
    ref = date(2026, 6, 1)
    with tempfile.TemporaryDirectory() as td:
        f_stale = Path(td) / "2026-01-01-pattern-stale.md"
        f_stale.write_text(base.format(status="active", verified_on="2026-01-01"), encoding="utf-8")
        warns = mod.check_staleness(f_stale, max_age_days=90, today=ref)
        assert any("Stale active entry" in w for w in warns), f"Expected stale warning, got {warns}"

        f_fresh = Path(td) / "2026-05-20-pattern-fresh.md"
        f_fresh.write_text(base.format(status="active", verified_on="2026-05-20"), encoding="utf-8")
        assert mod.check_staleness(f_fresh, max_age_days=90, today=ref) == []

        f_archived = Path(td) / "2026-01-01-pattern-archived.md"
        f_archived.write_text(base.format(status="archived", verified_on="2026-01-01"), encoding="utf-8")
        assert mod.check_staleness(f_archived, max_age_days=90, today=ref) == []


def main() -> int:
    test_valid_entry()
    test_missing_fields_and_invalid_enum()
    test_staleness_ttl()
    print("test_validate_memory: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
