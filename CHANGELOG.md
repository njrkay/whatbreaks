# Changelog

## 0.2.0 — 2026-12-19

- Network rules treat any public range of /8 or wider (IPv6 /16 or wider) as open to the
  internet, so `0.0.0.0/0` split into halves or quarters is no longer rated OK. The check uses an
  explicit list of non-internet blocks, so results are the same on every Python version. Azure
  database firewall rules given as start/end addresses get the same check.
- A rule that crashes on a resource is reported as CRITICAL for a data store being deleted or
  replaced, HIGH for other data-store changes and MEDIUM otherwise (was INFO), so a crash can no
  longer leave the verdict at OK.
- New `tests/test_regressions.py` (14 checks), run in CI.
- Python 3.10+ is required (was 3.9+).
- The skills no longer pre-approve shell commands (only Read, Glob and Grep), so Claude Code asks
  before running the analyzer, `terraform show`, or the approval script.
- The apply gate denies the standard way, with the reason on stderr and exit status 2, and never
  writes to stdout, so it has no way to approve a tool call or change its input. Its text holds
  no printf formatting or backslash escape sequences.
- Windows (Git Bash): CI runs the analyzer and the apply-gate scenarios on Windows;
  `.gitattributes` keeps `*.sh` in LF so Windows checkouts do not break the hook.

## 0.1.0 — 2026-09-27

First release.

- `review` skill: verdict-first risk review of Terraform / OpenTofu / Terragrunt plans from
  `terraform show -json` output (chat, Cowork, Claude Code), with a manual path for pasted plan text.
- `approve` skill: user-only acceptance of a BLOCK verdict; `--revoke`.
- Apply gate hook (plain bash; nothing else runs but a hash tool): denies `apply`/`destroy` until the exact plan file has
  been reviewed; understands wrappers, shells, `-chdir`, chains, and fails closed, including on
  commands too large to parse within the hook timeout.
- Deterministic analyzer (stdlib only) with destructive, safety, exposure, IAM, and plan-level rule
  families; rename detection; sensitive-value masking; local-account inference.
- `redact_plan.py` for sharing plans safely.
- 26 fixture plans with unit tests, 184 hook scenarios, 27 eval cases.
