# Changelog

## 0.2.0 — 2026-12-19

Directory edition. The Claude directory now accepts only Markdown from this publisher, so this
edition carries the WhatBreaks rules as a written rule book that Claude follows, and the
deterministic analyzer, apply gate and tests stay in the full edition on the `full-edition` branch.

- New rule book in the review skill's references, one file per rule family: every rule (WB-D, WB-S, WB-N, WB-I, WB-P, WB-X) with its
  trigger, severity, false-alarm guards and fix, so reviews keep the same rule IDs and verdicts.
- Network rules treat any public range of /8 or wider (IPv6 /16 or wider) as open to the
  internet, so `0.0.0.0/0` split into halves or quarters is no longer rated OK. Azure database
  firewall rules given as start/end addresses get the same check.
- A resource that cannot be evaluated is rated CRITICAL for a data store being deleted or
  replaced, HIGH for other data-store changes and MEDIUM otherwise, so it can never leave the
  verdict at OK.
- Apply protection: Claude applies only a saved plan file reviewed in the conversation, and never
  a BLOCK plan until you accept the findings or use the approve command.
- Skills request only Read, Grep and Glob.

## 0.1.0 — 2026-09-27

First release.

- `review` skill: verdict-first risk review of Terraform / OpenTofu / Terragrunt plans from their
  JSON rendering (chat, Cowork, Claude Code), with a manual path for pasted plan text.
- `approve` skill: user-only acceptance of a BLOCK verdict, with revoke.
- An apply gate for Claude Code and Cowork that refused apply until the exact plan file had been
  reviewed.
- A deterministic analyzer with destructive, safety, exposure, IAM, and plan-level rule
  families; rename detection; sensitive-value masking; local-account inference.
- 26 fixture plans with unit tests, 184 gate scenarios, 27 eval cases.
