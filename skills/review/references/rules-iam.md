# WhatBreaks rules: IAM widening (WB-I)

Part of the rule book; read `rules` (in this folder) first for the ground rules (sections 0.1 to 0.6) and the verdict.

## 6. IAM rules (WB-I)

### WB-I006: Organization service control policy removed

Kind delete of `aws_organizations_policy` or `aws_organizations_policy_attachment`: HIGH (the
destructive rule reports it too). Fix: confirm the service control policy is superseded first.

### 6.1 Policy documents (WB-I001, WB-I000)

**Attributes** (top level, any type): `policy`, `assume_role_policy`, `inline_policy`,
`key_policy`, `repository_policy`, `resource_policy`, `access_policies`, `policy_document`,
`secret_policy`, `bucket_policy`, `trust_policy`. Skip one absent from `after` or unknown. A value is
a JSON string starting `{`, an object, a list of those, or blocks with a string `policy` field
(`aws_iam_role.inline_policy`). Text that does not parse is skipped silently. `Statement` is an
object or a list.

**Context:** trust document = attribute `assume_role_policy` (any type) or `trust_policy` on
`aws_iam_role`. Resource-policy context = type in `aws_s3_bucket_policy`, `aws_sqs_queue_policy`,
`aws_sns_topic_policy`, `aws_kms_key`, `aws_ecr_repository_policy`,
`aws_secretsmanager_secret_policy`, `aws_lambda_permission`, `aws_opensearch_domain_policy`,
`aws_elasticsearch_domain_policy`, `aws_efs_file_system_policy`, `aws_backup_vault_policy`,
`aws_glacier_vault`, `aws_api_gateway_rest_api_policy`, `aws_iot_policy`,
`aws_cloudwatch_log_resource_policy`, `aws_s3_bucket`, `aws_sqs_queue`, `aws_sns_topic`,
`aws_ecr_repository`, `aws_secretsmanager_secret`, `aws_vpc_endpoint`,
`aws_codeartifact_domain_permissions_policy`, `aws_lambda_layer_version_permission`,
`aws_ses_identity_policy`, `aws_eventbridge_bus_policy`, `aws_cloudwatch_event_bus_policy`,
`aws_efs_access_point`, `aws_media_store_container_policy`; or, for the after document only, the
attribute is `key_policy`, `repository_policy`, `resource_policy`, `secret_policy` or
`bucket_policy`. Anything else is an identity policy.

**Per Allow statement** (missing `Effect` = Allow; actions lower-cased). Has Condition = non-empty
`Condition`. Source-scoped = a condition key (lower-cased) in `aws:sourcearn`, `aws:sourceaccount`,
`aws:sourceowner`, `aws:principalorgid`, `aws:principalaccount`, `aws:sourcevpce`, `aws:sourcevpc`,
`aws:principalarn`, `aws:sourceip`, `aws:vpcsourceip`, `aws:principalorgpaths`, `aws:resourceorgid`.
Resource all = `Resource` is `*` or has an element that is exactly `*` (an ARN ending `/*` is not
resource all), or no `Resource` and no `NotResource` in a non-trust
document, or `NotResource` present. Wildcard principal = `Principal` is `*`, or a map whose `AWS` (or
`*`) value contains `*`.

**Step A, principals** (trust documents, and resource-policy statements that have `Principal` or
`NotPrincipal`; identity policies skip it):

| Signature | Severity | When |
|---|---|---|
| Allow with NotPrincipal (everyone except the listed) | HIGH | `NotPrincipal` present, `Principal` absent |
| Principal * scoped by a source condition | LOW | wildcard principal, source-scoped |
| Role can be assumed by any AWS principal (trust) / Resource policy grants public access | CRITICAL; HIGH with a non-scoping Condition | wildcard principal, not source-scoped |
| Account-level trust (this account's root) | INFO | principal map has only the `AWS` key and every value is the local account (0.5) as an ARN ending `:root` or a bare 12-digit ID |
| Trust for account ACCT (+ "(possibly cross-account)" without a local account) | MEDIUM; LOW with Condition | otherwise, per 12-digit account under the `AWS` key of `Principal` (ARN or bare ID) other than the local account; service principals and same-account role ARNs give nothing |
| GitHub OIDC trust without a `sub` condition | HIGH | trust document; the `Federated` key of `Principal` names the GitHub Actions token issuer and the Condition text lacks `:sub` |
| Federated trust without conditions | HIGH | trust document; other `Federated` value with no Condition and not an AWS service provider (value without `amazonaws`) |

A trust document stops after step A. A resource-policy statement whose only principal is the local
root, with an action ending `:*` and resource all, also stops (the standard "enable IAM" statement).
All others go on to step B.

**Step B, actions** (rows 1 to 3 end the statement; 4 to 7 are independent):

| # | Signature | Severity | When |
|---|---|---|---|
| 1 | Full administrative access (Action * on Resource *) | CRITICAL; HIGH with Condition | `*` in actions, resource all |
| 2 | All actions on specific resources | MEDIUM | `*` in actions, not resource all, not resource-policy context |
| 3 | Allow with NotAction (inverted allow) | HIGH | `NotAction` present, `Action` empty or absent |
| 4 | Service-wide wildcard: SVC:* | HIGH; MEDIUM with Condition | an action ends with `:*` (such as `s3:*`), resource all |
| 5 | iam:PassRole on any role | HIGH (Condition does not lower it) | `iam:passrole` or `iam:*`, resource all |
| 6 | Privilege-escalation capable action(s) | HIGH; MEDIUM with Condition; MEDIUM when the only one is the literal `sts:assumerole` (`sts:*` stays HIGH) | resource all, `*` not in actions, an action in the catalog escalation list or a trailing wildcard covering one (`iam:put*`, `iam:create*`, `lambda:*`, `sts:*`); `iam:*` itself excluded |
| 7 | Allow with NotResource | MEDIUM | `NotResource` present, actions non-empty, `*` not in actions |

So `lambda:*` on `*` gives 4 and 6; `iam:*` on `*` gives 4 and 5. Mid-string wildcards
(`iam:*Policy`) are not expanded.

**Signature key:** the signature kind plus the statement `Sid` (empty if none), plus the account
for account trust, and the matched actions for wildcard-principal, service-wildcard and escalation
signatures. Severity is not part of the key.

### WB-I001: TITLE (new risky statement)

Per attribute, every after signature whose key is not among the before keys (none for create) is a
WB-I001 at its own severity, including the INFO account-level trust. What: "`attr`: DETAIL" (withheld
if the attribute is sensitive on either side). Fix by title:

| Title contains | Fix |
|---|---|
| Full administrative access | Replace Action/Resource `*` with the specific actions and ARNs; if admin is truly required, scope it with conditions (source IP/VPC, MFA, tags) and a permissions boundary |
| assumed by any | Name the exact principals (account IDs, role ARNs) and add `aws:PrincipalOrgID` or `sts:ExternalId` |
| grants public access | If it must be public, serve via a CDN (CloudFront with Origin Access Control) and keep the resource private; else restrict Principal and add `aws:PrincipalOrgID` or `aws:SourceArn` |
| possibly cross-account | Verify the account is yours/expected; add `sts:ExternalId` or `aws:PrincipalOrgID` |
| GitHub OIDC | StringLike on the token `:sub` (the repository-and-branch form, or the repository-and-environment form) and StringEquals on `:aud` = the STS audience |
| NotAction or NotResource | Rewrite as an explicit allow-list; use NotAction only in Deny statements |
| Service-wide | List the specific actions (such as `s3:GetObject`) and scope Resource to the ARNs used |
| PassRole | Scope `iam:PassRole` to specific role ARNs (or a path) with `iam:PassedToService` conditions |
| escalation | Remove or scope these actions to specific policy/role ARNs; they let a principal grow its own permissions |
| anything else | Scope the statement to specific actions and resources |

### WB-I000: Pre-existing: TITLE

An after signature whose key is among the before keys of the same attribute: INFO, whatever its own
severity; pre-existing INFO signatures are dropped. Never on create. Changing the Sid or adding
another wildcard action makes it new (WB-I001); adding a Condition keeps the key, so it stays
pre-existing. Quirk: before documents use only the type-based resource-policy context, so a
principal signature in `key_policy`, `bucket_policy` and the like on a type outside the list is not
seen before and comes out as WB-I001 again. Fix: not introduced by this plan, but worth fixing
separately.

### WB-I002: Attaches administrator-level / broad managed policy: NAME

Attributes `policy_arn`, `managed_policy_arns`, `policy_arns` (any type, not unknown); new ARNs =
after minus before (all on create). CRITICAL if the ARN ends (case-insensitive) with
`/AdministratorAccess` or `/IAMFullAccess`; HIGH if it contains `PowerUserAccess`, `FullAccess` or
`AdministratorAccess-` (`AmazonS3FullAccess`, `AdministratorAccess-Amplify`). Other or already
attached ARNs: nothing. Fix: a customer-managed policy scoped to what the workload uses (IAM Access
Analyzer can generate one from CloudTrail).

### WB-I003: Long-lived credential created / Console login profile created

Kind create only. MEDIUM for `aws_iam_access_key`, `google_service_account_key`,
`azuread_application_password`, `azuread_service_principal_password` (fix: prefer roles or workload
identity federation; if a key is unavoidable, rotate it and keep it out of state outputs). LOW for
`aws_iam_user_login_profile` (fix: prefer SSO/identity center; require MFA).

### WB-I004: Grants ROLE to allUsers / allAuthenticatedUsers

Types starting `google_` and containing `_iam_`. New members = after `members` + `member` minus
before (all on create). Exactly `allUsers`: CRITICAL (fix: remove the public binding; use signed URLs
or IAP). Exactly `allAuthenticatedUsers`: HIGH (fix: bind specific principals or groups).

### WB-I005: Grants broad role (GCP) / Assigns ROLE at SCOPE (Azure)

- **GCP** (`google_*_iam_*`): after `role` non-empty and (create, role changed, or new members);
  severity from `resource-catalog.md` § Broad cloud roles (GCP); unlisted roles give nothing. Fix:
  the narrowest predefined role, scoped to the resource rather than the project.
- **Azure** (`azurerm_role_assignment`, create or update, not replace): role =
  `role_definition_name` lower-cased, or if empty the built-in GUID ending `role_definition_id`:
  the built-in role definition IDs (the fixed GUIDs Azure publishes) of Owner, Contributor,
  User Access Administrator and Role Based Access Control Administrator; match a
  `role_definition_id` that ends in one of them. Base severity
  from § Broad cloud roles (Azure). Broad scope = `scope` is `/subscriptions/ID` (optional trailing
  slash, nothing after) or names a management group (its path goes through the Microsoft management provider): keep the base. Narrower:
  CRITICAL to HIGH, HIGH to MEDIUM, **MEDIUM stays MEDIUM**; a sensitive scope counts as narrow. Fix:
  least-privileged built-in role at the narrowest scope; Owner and User Access Administrator only
  for break-glass identities.

### WB-I007: Authoritative IAM policy (replaces all bindings)

`google_*_iam_*` types ending `_iam_policy`, kind create or update, whatever changed: MEDIUM. Fix:
prefer `*_iam_member` / `*_iam_binding` unless you intend to own every binding.

### WB-I008: Binds ROLE to SUBJECTS

`kubernetes_cluster_role_binding`, `kubernetes_cluster_role_binding_v1`, `kubernetes_role_binding`,
`kubernetes_role_binding_v1`, kind create or update, judged on the after value (not a delta):
`role_ref[0].name` is `cluster-admin`, `admin` or `edit` and there is at least one `subject[]`.
CRITICAL if a subject name starts with `system:authenticated` or `system:unauthenticated` or equals
`system:serviceaccounts`; else HIGH for `cluster-admin`, MEDIUM for `admin`/`edit`. Fix: bind admin
roles to specific groups or service accounts, never to `system:authenticated` or
`system:unauthenticated`.

