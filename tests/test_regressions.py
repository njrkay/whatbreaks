#!/usr/bin/env python3
"""Regression tests for misses found by probing the engine after the fixtures were written.
Run with plain `python3 tests/test_regressions.py` or under pytest."""

from __future__ import annotations

import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANALYZER = os.path.join(ROOT, "skills", "review", "scripts", "analyze_plan.py")
SG_PLAN = os.path.join(ROOT, "evals", "sg-open-port-22", "resources", "plan.json")
RDS_PLAN = os.path.join(ROOT, "evals", "rds-replace", "resources", "plan.json")


def _load():
    spec = importlib.util.spec_from_file_location("analyze_plan", ANALYZER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def _sg_plan_with(cidrs: str) -> dict:
    with open(SG_PLAN) as f:
        text = f.read()
    return json.loads(text.replace('"0.0.0.0/0"', cidrs))


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(("PASS  " if ok else "FAIL  ") + name + (f"  ({detail})" if detail and not ok else ""))
    return ok


def main() -> int:
    ap = _load()
    results = []
    # The internet split into halves or quarters must still be "open to the internet".
    for label, cidrs in [("split into /1 halves", '"0.0.0.0/1","128.0.0.0/1"'),
                         ("one /2 quarter", '"0.0.0.0/2"'),
                         ("IPv6 split into halves", '"::/1","8000::/1"')]:
        r = ap.analyze(_sg_plan_with(cidrs))
        results.append(check(f"wide range, {label} -> BLOCK", r["verdict"] == "BLOCK", r["verdict"]))
    # Narrow or private ranges must not raise a false alarm.
    for label, cidrs in [("private 10.0.0.0/8", '"10.0.0.0/8"'), ("office /24", '"203.0.113.0/24"')]:
        r = ap.analyze(_sg_plan_with(cidrs))
        results.append(check(f"narrow range, {label} -> not BLOCK", r["verdict"] != "BLOCK", r["verdict"]))
    # A rule that crashes on a data store must raise the verdict, not leave it at OK.
    def boom(_ch):
        raise RuntimeError("simulated rule crash")
    for name in ("rule_destructive", "rule_safety", "rule_network", "rule_iam"):
        setattr(ap, name, boom)
    with open(RDS_PLAN) as f:
        r = ap.analyze(json.load(f))
    db = [x for x in r["findings"] if x["rule"] == "WB-X000" and x["address"] == "aws_db_instance.main"]
    results.append(check("rule crash on a database -> HIGH, verdict not OK",
                         bool(db) and all(x["severity"] == "HIGH" for x in db) and r["verdict"] != "OK",
                         r["verdict"]))
    failed = results.count(False)
    print(f"\n{len(results)} regression checks, {failed} failed")
    return 1 if failed else 0


def test_regressions():  # pytest entry point
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
