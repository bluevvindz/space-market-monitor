"""Refuse to build the site from a data snapshot whose own pipeline run did not pass (audit 03).

Usage: python3 scripts/check_snapshot.py data/public/v1/status.json   -> exit 0 only for a published, passing run.
"""
from __future__ import annotations

import json
import sys


def ok(status: dict) -> bool:
    return status.get("gate") == "passed" and bool(status.get("published")) and status.get("status") in ("ok", "degraded")


if __name__ == "__main__":
    s = json.load(open(sys.argv[1]))
    print("snapshot", s.get("run_at"), s.get("status"), s.get("gate"), "published" if s.get("published") else "NOT published")
    sys.exit(0 if ok(s) else 1)
