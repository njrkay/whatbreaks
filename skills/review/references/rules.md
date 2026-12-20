# WhatBreaks rule book

The complete rule set for reviewing a plan in JSON form (the JSON rendering of a saved plan file),
applied by reading the JSON. Every finding carries the rule ID, severity and fix given here, so two
reviews of the same plan reach the same verdict. These are the exact rules of the WhatBreaks 0.2.0
analyzer, written out for review by hand.

Look things up in the companion references rather than repeating them:
`resource-catalog.md` (tiers: § Data tier, § Outage tier, § Versioned tier, § Trivial tier,
§ Heuristics for types not listed; § Ports treated as admin/database ports; § IAM actions treated as
privilege-escalation capable; § Broad cloud roles), `reading-a-plan.md` (JSON keys, `action_reason`
meanings), `fix-playbook.md` (`moved`, `removed`, `lifecycle` and other snippets).

---

## Where each family lives

| Rules | File |
|---|---|
| WB-P plan level, WB-D destructive | `rules-destructive` |
| WB-S safety mechanisms | `rules-safety` |
| WB-N network and public exposure | `rules-exposure` |
| WB-I IAM widening | `rules-iam` |
| WB-X a resource you cannot evaluate | this file, last section |

Read this file first, then each family file as you reach that step of the review.

## 0. Ground rules

### 0.1 What is evaluated

Resource rules (D, S, N, I) look only at `resource_changes[]` entries with `mode` = `managed`; data
sources never produce resource findings. The **kind** comes from the list in `change.actions`: only
`no-op` (or an empty list) is a no-op; only `create` is a create; only `update` is an update; only
`delete` is a delete; only `read` is a read; only `forget` is a forget; both `delete` and `create`,
in either order, is a replace (with `create` first it is create_before_destroy); any other combination keeps its own kind (D and S ignore it, N and I treat
it like an update). For a create, `before` is treated as empty; a replace compares `before` and
`after` like an update.

| Family | Runs on kinds |
|---|---|
| WB-D destructive | delete, replace, forget |
| WB-S safety | create, update, replace |
| WB-N exposure | all except delete, read, no-op, forget |
| WB-I IAM | all except read, no-op, forget; on delete only WB-I006 |
| WB-P plan level | the plan as a whole |

### 0.2 Tiers

Each type has a tier (data, outage, versioned, trivial, default) from `resource-catalog.md`:
explicit lists first, then the trivial prefixes, then § Heuristics (sub-resource suffix, then data
words, then outage words, else default). So `local_db` is trivial. Tier severity on **delete**: data CRITICAL, outage HIGH,
default MEDIUM, versioned MEDIUM, trivial LOW. On **replace** the same except versioned LOW.

### 0.3 Values unknown until apply

An attribute is unknown **only** when `after_unknown[attr]` is literally `true` at the top level;
a list or map there (such as `[{}]` or `[false, false]`) only records structure. A rule that "skips
if unknown" skips silently; elsewhere an unknown value is absent or null in `after`, so comparisons
needing it do not fire. An unknown value alone is not a finding (mention many of them in prose).

### 0.4 Sensitive-value masking

An attribute is sensitive on a side when `after_sensitive[attr]` (or `before_sensitive[attr]`) is
`true` or a list/map containing `true` anywhere; then the whole attribute is sensitive. Never quote
it: write `«sensitive»` or "details withheld: the attribute is marked sensitive", and rate the
finding exactly as if it were visible. The analyzer masked S001/S002 values (if sensitive on either
side), the S008 old boundary, N001 sources (for `aws_security_group`/`aws_default_security_group`
`ingress`, `google_compute_firewall` `source_ranges`, `azurerm_network_security_group`
`security_rule`), I000/I001 statement details (policy attribute sensitive on either side), I005 GCP
members and Azure scope. By hand, mask every value you quote. Long values are cut at 120 characters.

### 0.5 Local account inference (AWS)

Scan every string in `before` and `after` of every `resource_changes` entry (all modes) for ARNs
made of the `arn` prefix, the partition, a service, a region and a 12-digit account ID, separated by
colons (the region may be empty, as in the IAM ARN of an account's root user). The **local account** is the 12-digit account seen most often
(tie: the first seen); none if no ARN carries one. Used by the IAM principal checks (6.1): the
local root as sole principal is INFO, and the local account is never reported as trusted
cross-account. With no local account, account titles add "(possibly cross-account)".

### 0.6 Rename detection (before the D rules)

A delete is paired as a likely rename when all hold:

1. It is a managed delete with an object `before` and `action_reason` =
   `delete_because_no_resource_config` or `delete_because_no_module`.
2. A managed create of the **same type** with an object `after`, not already paired, exists.
   Creates are tried in plan order; first match wins; each create pairs at most once.
3. For each attribute of the delete's `before`: skip names `id`, `arn`, `tags_all`, `unique_id`,
   `self_link`, `etag`, `fingerprint`, `creation_date`, `created_at`, `url`, `uri`,
   `hosted_zone_id`, `address`, `endpoint`, `resource_id`, `owner_id`, `policy_id`, `version`,
   `latest_version`; skip old values null, `""`, `[]`, `{}`; skip attributes unknown, missing or null
   in the create. Every remaining (comparable) attribute must be exactly equal in the create (false
   and 0 count; lists and maps compare whole).
4. At least one attribute was comparable.

A paired delete becomes WB-D002 "Destroy and recreate TYPE (looks like a rename)" with the rename
fix. Severity is **not** lowered. The paired create gets no destructive finding.

---

## 1. Findings, verdict, ordering

A finding has rule ID, severity, category, address (`(plan)` for plan level), type, action, title,
What, Fix. Categories: WB-X analyzer, WB-D destructive, WB-N exposure, WB-I iam, WB-P plan, WB-S
safety. One resource can carry several findings; within one document, statements with the same
signature key (see `rules-iam`) are reported once.

**Verdict:** BLOCK if any CRITICAL (do not apply until resolved or explicitly approved); else WARN if
any HIGH (apply only once understood and accepted); else REVIEW if any MEDIUM (read them before
applying); else OK (no critical, high or medium findings; with LOW/INFO add "N low and M info
finding(s) worth a glance"). LOW and INFO never change the verdict.

**Ordering:** severity (CRITICAL, HIGH, MEDIUM, LOW, INFO), then category name alphabetically
(analyzer, destructive, exposure, iam, plan, safety), then address; ties keep discovery order
(resources in plan order, per resource D, S, N, I; plan level last). The analyzer listed at most 60
findings and counted the rest as omitted.

**Other changes:** managed, non-no-op changes whose address is in no finding, grouped create,
update, replace, delete, forget, at most 12 addresses per group then "+N more".

---

## 7. WB-X000: a resource you cannot evaluate

The analyzer ran each family (D, S, N, I) on each resource and, if one failed, reported WB-X000
rather than skipping. By hand, raise it when a rule needs something you cannot read or interpret: the
entry's shape is not what the rule expects (a block where a list should be, an unfamiliar nested
policy, ingress or firewall layout), or the JSON slice is unreadable.

- One per resource per family that could not be evaluated. Title "Rule FAMILY could not be
  evaluated".
- Severity: CRITICAL if the tier is data and the kind is delete or replace; HIGH if the tier is data
  with any other kind; MEDIUM otherwise. Never INFO, so an unchecked resource cannot leave the
  verdict at OK.
- Fix: Review this resource manually.
- The other families and the plan-level rules still apply. Unparseable policy JSON (6.1) and values
  merely unknown until apply (0.3) are not WB-X000 cases.
