# WhatBreaks rules: plan level and destructive (WB-P, WB-D)

Part of the rule book; read `rules` (in this folder) first for the ground rules (sections 0.1 to 0.6) and the verdict.

## 2. Plan-level rules (WB-P)

Over managed entries that are not no-op: `n_del` = deletes **without** `deposed`; `n_cre`, `n_upd`,
`n_rep` = creates, updates, replaces; `heavy` = non-deposed deletes and replaces of tier data,
outage or default.

| ID | Title | Severity | Trigger and guards | Fix |
|---|---|---|---|---|
| WB-P001 | Plan errored | CRITICAL | top-level `errored` is `true` | Fix the error and re-plan. |
| WB-P002 | Partial plan (targeting or exclusion, or deferred changes) | HIGH | top-level `complete` is `false` (missing does not count) | Use targeting only for recovery; follow up with a full plan. |
| WB-P003 | This is a destroy plan: N resources will be destroyed | CRITICAL if any counted delete is data or outage tier, or `n_del` >= 10; else HIGH | `n_del` >= 3 and `n_cre`, `n_upd`, `n_rep` all 0; deposed deletes not counted; forgets do not prevent it | Confirm the intended workspace and backend and that destroying everything is the goal; if the state file is missing, STOP. |
| WB-P004 | Large blast radius: N non-trivial destroys/replacements | HIGH | `heavy` >= 10 and WB-P003 did not fire | Split into smaller applies, or use a maintenance window with a tested rollback. |
| WB-P005 | Drift detected | INFO | `resource_drift` is a non-empty list; list first 8 addresses, and separately drift entries with actions exactly `["delete"]` as "no longer exist" (first 5) | Keep the manual changes (`ignore_changes` or update config) or let this apply revert them. |
| WB-P006 | N resource(s) imported into state | INFO | any entry (any mode) with non-empty `importing` inside `change`; list first 6 | Compare imported attributes with the configuration after apply. |

---

## 3. Destructive rules (WB-D)

### WB-D001 / WB-D002: Destroy TYPE

- Trigger: kind delete. ID WB-D002 when `action_reason` starts with `delete_because_`, else WB-D001
  (no reason, as in a destroy run).
- Severity: tier severity on delete (0.2).
- Deposed entry (`deposed` present): LOW, title "Destroy TYPE (deposed)", fix "No action needed;
  this removes a leftover object from an earlier create-before-destroy." Overrides all below.
- What: the resource is destroyed, its tier meaning, the reason in words, then the snapshot notes.
- Fix, first match wins:
  1. Rename pair (0.6): add `moved { from = OLD / to = NEW }` (one attribute per line) and re-plan;
     the pair becomes a no-op and the object keeps its data. Confirm a rename was the intent; if the
     old object should really go, take a backup first.
  2. `delete_because_no_resource_config` / `delete_because_no_module`: `moved` block if renamed or
     moved into or out of a module; `removed` block (Terraform 1.7 or later) or removal from state to
     keep it running unmanaged; destroy only if truly no longer needed.
  3. `delete_because_wrong_repetition` / `delete_because_count_index` / `delete_because_each_key`:
     an index/key shift, not a removal; `moved` blocks from each old index/key to the new one, or
     `for_each` with stable keys.
  4. Data tier: snapshot/backup or export, verify a restore, confirm nothing still reads it;
     consider `lifecycle { prevent_destroy = true }`.
  5. Outage tier: confirm dependents (DNS, clients) tolerate the removal or identifier change; use a
     maintenance window if not.
  6. Trivial: low impact; confirm it is intentional.
  7. Otherwise: confirm the removal is intentional and nothing depends on it.

**Snapshot notes** (appended to What of deletes and replaces; read from `before`):

| Condition | Note |
|---|---|
| `skip_final_snapshot` true on `aws_db_instance`, `aws_rds_cluster`, `aws_docdb_cluster`, `aws_neptune_cluster`, `aws_redshift_cluster` | NO final snapshot; data gone once the delete completes |
| `deletion_protection` true (any type) | the apply will FAIL here unless protection is turned off first |
| `force_destroy` true on `aws_s3_bucket`, `google_storage_bucket`, `aws_ecr_repository` | all objects/images inside are deleted too |
| `backup_retention_period` = 0 on `aws_db_instance`, `aws_rds_cluster` | no automated backups to restore from |
| `aws_kms_key`, `aws_kms_external_key` | scheduled deletion, recoverable for `deletion_window_in_days` days, then everything encrypted with it is unreadable |
| `aws_secretsmanager_secret` with `recovery_window_in_days` = 0 | deleted immediately, no recovery window |
| `kubernetes_namespace`, `kubernetes_namespace_v1`, `azurerm_resource_group`, `google_project` | deletes EVERYTHING inside, including resources Terraform does not manage |

### WB-D003: Replace TYPE

- Trigger: kind replace. Severity: tier severity on replace (versioned LOW). create_before_destroy
  changes wording only.
- What: the order (versioned: new version, old retired; create first; trivial: delete and create;
  otherwise delete first with downtime between), the tier meaning, the forcing attributes from
  `change.replace_paths` as HCL paths (`["vpc_config", 0, "subnet_ids"]` is
  `vpc_config[0].subnet_ids`), the reason, and, if walking a replace path into `after_unknown` ends at
  literal `true`, "the replacement is driven by a value not known until apply". Then snapshot notes.
- Fix:
  - Versioned: expected; confirm consumers pick up the new version, then apply.
  - Trivial: low impact; confirm the change is intentional.
  - Otherwise: decide whether the change to the forcing attribute(s) is worth recreating; revert it,
    keep the live value with `lifecycle { ignore_changes = [ATTR] }` if it drifted, or migrate data
    first (snapshot and restore, or blue-green). Outage tier adds: `create_before_destroy = true`
    shortens the outage when the name can exist twice; a fixed name collides.
  - `replace_because_tainted` (non-versioned, non-trivial) replaces that text: the resource is
    tainted; if healthy, clear the taint instead of recreating.
  - `replace_by_request` replaces it with: a replacement was requested; confirm the
    address.
  - Data tier then always appends "Take a verified backup before applying regardless", and for
    `aws_db_instance`/`aws_rds_cluster` with a replace path starting `master_username`: a snapshot
    restore keeps the snapshot's master username, so create a new admin login in SQL instead.

### WB-D004: Forget TYPE (removed from state, not destroyed)

Kind forget (a `removed` block). LOW always. The resource becomes unmanaged: no drift detection,
never destroyed through Terraform. Fix: confirm that is intended; to destroy it instead, delete the
`removed` block and remove the resource from configuration.

---
