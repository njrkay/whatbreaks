# WhatBreaks rules: safety mechanisms (WB-S)

Part of the rule book; read `rules` (in this folder) first for the ground rules (sections 0.1 to 0.6) and the verdict.

## 4. Safety rules (WB-S)

Kinds create, update, replace. `b` = before (empty for create), `a` = after.

### Protection flags (WB-S001, WB-S002)

Top-level attributes on any type. Default fix: "Keep `ATTR = SAFE`" plus the note shown.

| Attribute | Safe | Label | S001 sev | S002 | Fix note |
|---|---|---|---|---|---|
| `deletion_protection` | true | deletion protection | HIGH | yes | turning it off is the first step of a deletion |
| `deletion_protection_enabled` | true | deletion protection | HIGH | no | unless deletion is intended |
| `enable_deletion_protection` | true | deletion protection | HIGH | no | unless deletion is intended |
| `prevent_destroy` | true | prevent_destroy | HIGH | no | |
| `skip_final_snapshot` | false | final snapshot on delete | HIGH | yes | also set `final_snapshot_identifier` |
| `force_destroy` | false | force_destroy guard | HIGH | no | with it on, a destroy deletes all contents |
| `force_delete` | false | force_delete guard | MEDIUM | no | unless contents should go |
| `enable_key_rotation` | true | KMS key rotation | LOW | no | |
| `storage_encrypted` | true | storage encryption | HIGH | yes | changing it forces replacement on most engines |
| `encrypted` | true | encryption at rest | HIGH | yes | |
| `kms_key_enabled` | true | KMS encryption | HIGH | no | |
| `enable_logging` | true | logging | HIGH | no | disabling it blinds audit/detection |
| `logging_enabled` | true | logging | MEDIUM | no | |
| `enable_log_file_validation` | true | CloudTrail log file validation | MEDIUM | no | so log tampering is detectable |
| `is_multi_region_trail` | true | multi-region trail | MEDIUM | no | other regions stay recorded |
| `multi_az` | true | Multi-AZ | MEDIUM | no | single-AZ removes automatic failover |
| `copy_tags_to_snapshot` | true | snapshot tagging | LOW | no | |
| `auto_minor_version_upgrade` | true | auto minor version upgrade | LOW | no | for security patches |
| `mfa_delete` | true | MFA delete | MEDIUM | no | |
| `purge_protection_enabled` | true | purge protection | HIGH | yes | else a deleted vault/key can be purged early |
| `soft_delete_enabled` | true | soft delete | HIGH | no | |
| `enable_rbac_authorization` | true | RBAC authorization | MEDIUM | no | |
| `https_traffic_only_enabled` | true | HTTPS-only | HIGH | yes | |
| `enable_https_traffic_only` | true | HTTPS-only | HIGH | yes | |
| `block_public_acls` | true | public ACL blocking | HIGH | yes, HIGH | unless the bucket is meant to be public |
| `block_public_policy` | true | public policy blocking | HIGH | yes, HIGH | unless the bucket is meant to be public |
| `ignore_public_acls` | true | public ACL ignoring | HIGH | yes, HIGH | unless the bucket is meant to be public |
| `restrict_public_buckets` | true | public bucket restriction | HIGH | yes, HIGH | unless the bucket is meant to be public |

**WB-S001: LABEL turned off on TYPE.** The attribute is in `a` or `b`, not unknown, `b[attr]`
equals the safe value exactly, and `a[attr]` is non-null and not the safe value. Severity from the
table. Fires on update/replace, never on create; not when after is null or before was already unsafe
or null. What: "`attr` changes from B to A, removing LABEL".

**WB-S002: Created without LABEL.** Kind create, attribute marked yes, not unknown, `a[attr]`
non-null and not safe. Severity: HIGH for the four S3 block/ignore/restrict flags; otherwise MEDIUM
if the tier is data or outage, else LOW. (A new `aws_db_instance` with `skip_final_snapshot = true`
is MEDIUM; with `deletion_protection = false`, another MEDIUM.)

**S3 public access block collapse.** On `aws_s3_bucket_public_access_block`, two or more
S001/S002 findings are replaced by one WB-S001 HIGH "S3 public access block disabled (N settings)".
Fix: keep all four true unless the bucket is deliberately public; prefer the account-level block plus
CloudFront for public content. `aws_s3_account_public_access_block` is not collapsed.

### Other safety rules

| ID | Title | Severity | Trigger | Does not fire | Fix |
|---|---|---|---|---|---|
| WB-S003 | Backup retention reduced | HIGH if after = 0, else MEDIUM | any type; `backup_retention_period` in `a`; both sides integers (not booleans); after < before | create (no before); null/unknown side | Keep retention at or above your recovery-point objective (7+ days for production). |
| WB-S004 | Point-in-time recovery disabled | MEDIUM | any type with `point_in_time_recovery`; enabled = first block's `enabled` truthy, or boolean true; enabled before, not after, after non-null | create; after null | Keep PITR on tables you cannot rebuild from source data. |
| WB-S005 | S3 versioning suspended | MEDIUM | `aws_s3_bucket_versioning`: `versioning_configuration[0].status` `Enabled` before, other non-empty value after; or `aws_s3_bucket`: `versioning[0].enabled` true before, false after (both lists non-empty) | create; after status null | Keep versioning enabled; use lifecycle rules for cost. |
| WB-S006 | KMS deletion window shortened | MEDIUM | `aws_kms_key`/`aws_kms_external_key`, `deletion_window_in_days` integers, after < before | | Keep 30 days for keys protecting durable data. |
| WB-S007 | KMS key disabled | HIGH | same types, `is_enabled` true before, false after | create | Confirm no live data depends on this key. |
| WB-S008 | Permissions boundary removed | HIGH | any type; `permissions_boundary` key in `a`; before non-empty; after empty/null; not unknown | create; boundary changed to another ARN | Keep the boundary unless the principal is retired. |
| WB-S009 | Minimum TLS version lowered | MEDIUM | any type; `min_tls_version`, `minimum_tls_version`, `ssl_policy` or `tls_policy` strings on both sides, different, after rank < before rank (below) | create | Keep TLS 1.2 or higher. |
| WB-S011 | Secret recovery window set to 0 | MEDIUM | `aws_secretsmanager_secret`, after `recovery_window_in_days` is integer 0 and before is not 0; **includes create** | | Keep a 7 to 30 day recovery window for secrets anything depends on. |
| WB-S012 | Log retention shortened | LOW | `aws_cloudwatch_log_group` (`retention_in_days`) or `google_logging_project_bucket_config` (`retention_days`); integers; before non-zero; after < before and (after = 0 or after < 7) | create | Confirm audit/compliance retention before shortening. |
| WB-S013 | Major engine upgrade OLD -> NEW (applied immediately) | MEDIUM if after `apply_immediately` is true, else LOW | `aws_db_instance`/`aws_rds_cluster`, kind **update** only; `engine_version` non-empty both sides, not unknown; text before the first dot differs (`13.4` to `14.1`, `5.7` to `8.0`) | replace, create, minor upgrades | Test the upgrade on a snapshot restore; take a manual snapshot first. |
| WB-S014 | Service scaled to zero | MEDIUM | `aws_ecs_service`, kind update, `desired_count` integer > 0 before, exactly 0 after | Cloud Run, Kubernetes deployments | Confirm this is intended (maintenance or decommission). |

**TLS rank (S009):** the digit after the first `1` that is optionally followed by `.` or `_` and
then a digit 0 to 3. `TLS1_2`, `1.2`, `TLS_1_2`, `Tls12` rank 2; `TLS1_0` 0; `TLS1_3` and
`ELBSecurityPolicy-TLS13-1-2-2021-06` 3. No such pattern ranks lowest (below 0), so
`ELBSecurityPolicy-2016-08` and `ELBSecurityPolicy-TLS-1-2-2017-01` both rank lowest and moving
between them does not fire.

**S012 note:** a drop to 0 fires although 0 means "never expire" on CloudWatch; report it as the
rule says and explain that meaning in prose.

### WB-S010: LABEL disabled / LABEL created disabled

| Type ends with | Attribute | Safe | Severity | Label |
|---|---|---|---|---|
| `aws_guardduty_detector` | `enable` | true | HIGH | GuardDuty detector |
| `aws_config_configuration_recorder_status` | `is_enabled` | true | HIGH | AWS Config recorder |
| `aws_macie2_account` | `status` | `ENABLED` | HIGH | Macie |
| `aws_securityhub_standards_control` | `control_status` | `ENABLED` | MEDIUM | Security Hub control |
| `aws_cloudwatch_metric_alarm` | `actions_enabled` | true | MEDIUM | alarm actions |
| `aws_cloudwatch_event_rule` | `state` | `ENABLED` | LOW | EventBridge rule |
| `aws_cloudwatch_event_rule` | `is_enabled` | true | LOW | EventBridge rule |
| `aws_ebs_encryption_by_default` | `enabled` | true | HIGH | EBS encryption by default |
| `google_compute_firewall` | `disabled` | false | MEDIUM | firewall rule |
| `azurerm_security_center_subscription_pricing` | `tier` | `Standard` | MEDIUM | Defender for Cloud plan |

Skip when after is null or unknown. Update/replace: before equals safe, after differs, gives "LABEL
disabled" at the table severity; fix "Keep LABEL enabled; disabling it removes detection or
protection." Create: after differs from safe **and** the table severity is HIGH gives "LABEL created
disabled" at MEDIUM; fix "Create LABEL enabled unless there is a documented reason not to." MEDIUM
and LOW controls never fire on create.

---
