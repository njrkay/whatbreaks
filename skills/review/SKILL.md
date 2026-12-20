---
name: review
description: >-
  Risk review of a Terraform, OpenTofu, or Terragrunt plan before apply: what the apply will
  destroy, replace, expose to the internet, or weaken (deletion protection, backups, IAM), ranked by
  severity with a fix for each finding, following the WhatBreaks rule book (rule IDs, tiers and a
  BLOCK / WARN / REVIEW / OK verdict). Use when the user shares a plan as JSON (pasted or uploaded;
  it has `resource_changes`) or pasted plan text (`Plan: N to add, N to change, N to destroy`,
  `must be replaced`, `forces replacement`), asks whether a plan is safe to apply, what it will do
  or what breaks, why a resource is being replaced or destroyed, or asks you to apply a plan
  (review it first). Not for writing or refactoring HCL, provider documentation questions, or
  backend and state-lock errors with no plan involved.
argument-hint: "[plan-file | plan.json]"
allowed-tools: Read Grep Glob
---

# Review a Terraform / OpenTofu plan

Produce a verdict-first risk review of a plan, then explain in plain language what would break,
and give the fix for each finding. The review itself changes nothing: while reviewing, never apply
or destroy anything, never edit configuration unless the user asks for the fix to be made, and never
print a value the plan marks as sensitive. Producing a plan, rendering it as JSON, or applying a
reviewed plan happen only when the user asks, and each command is shown to them for approval first
(section 1 and section 4).

The judgement comes from the rule book, not from intuition. Every finding you report carries the
rule ID, severity and fix that the rule book (the Markdown files in `references/` whose names start with `rules`) gives it, so two reviews of the same plan
reach the same verdict.

## 1. Get the plan as JSON

The argument may be empty, a binary plan file, or a JSON file. Work out which situation applies:

| Situation | What to do |
|---|---|
| A JSON file is named or attached | Use it. If it has `values` but no `resource_changes`, it is state, not a plan: ask for the JSON rendering of the saved plan file instead. |
| The user pasted plan JSON into the message | Work from the message. Do not copy it into the repository: it may contain secrets. |
| A binary plan file is named (for example `tfplan`) | It has to be rendered as JSON by the same tool and version that wrote it. Ask the user to do that, or offer to do it and wait for their approval of the exact command. Never reuse an old plan file the user did not name. |
| No plan yet, in a Terraform working directory | Offer to produce one: a plan saved to a file named `whatbreaks.tfplan`, with the var files and workspace the user normally uses, then its JSON rendering. Ask which root module if several candidates exist (`envs/*`, `stacks/*`). With Terragrunt save the plan under an absolute path, or it lands in Terragrunt's cache folder. If the directory is not initialised, say so and let the user decide: initialising touches the backend. |
| The user pasted plan **text** | Review it with `references/reading-a-plan.md` §2, and say the review was made from text, which hides some attributes. |
| The JSON is on one long line (the usual rendering) | Read and Grep cannot work through one huge line. Ask the user for an indented copy (any JSON formatter, indent 2), or offer to make one beside the original and wait for approval of the exact command. Review the indented copy. |

Which tool: Terragrunt when the module has a Terragrunt configuration file; OpenTofu when the
project pins an OpenTofu version, the provider lock file points at OpenTofu's own registry, or only
OpenTofu is available; otherwise Terraform. Never suggest applying a plan to "see what happens". Never plan a destroy
unless the user asked to review one.

## 2. Work through the plan

Use only Read, Grep and Glob on the JSON. Read the `rules` file in `references/` first, then each family
file as you reach its step, in this order:

1. **Plan level** (`rules-destructive`). Look at `errored`, `complete`, `applyable`, `resource_drift`, `output_changes`
   and the counts of each action. Apply the WB-P rules (errored plan, partial plan, destroy plan,
   blast radius, drift, imports).
2. **Inventory.** In the indented file, find where each top-level section starts (the keys indented
   by exactly two spaces) and work inside the `resource_changes` range. Search for the word
   `actions` with a few lines of context before and after to get each entry's address and action,
   then Read each entry you need by line offset. Count creates, updates, deletes, replaces (`["delete","create"]` or
   `["create","delete"]`) and forgets. Skip `no-op` and `read`.
3. **Destructive (WB-D,** `rules-destructive`**).** For every delete and replace, read the entry, find its tier in
   `references/resource-catalog.md`, decode `action_reason` and `replace_paths`, and check for a
   rename (a delete with no configuration next to a create of the same type with matching
   identifiers): if it looks like one, say so and give the `moved` block.
4. **Safety (WB-S,** `rules-safety`**).** For every create, update and replace, compare `before` and `after` on the protection
   attributes the rule book lists (`deletion_protection`, `skip_final_snapshot`, `force_destroy`,
   backup retention, versioning, public access blocks, encryption, logging, deletion windows,
   major upgrades applied immediately, services scaled to zero).
5. **Exposure (WB-N,** `rules-exposure`**).** For every create, update and replace of a type the rule book names (network,
   database, bucket, function, cluster, load balancer, repository), look for internet-wide sources: the all-IPv4 range (all-zero address, prefix /0),
   the all-IPv6 range (prefix /0), a source of just an asterisk, and **any public range of /8 or wider (IPv6 /16 or wider)**, including
   the all-IPv4 range split into halves or quarters and Azure start/end address pairs. Private ranges
   such as the RFC 1918 blocks are not internet. Rate by port with the catalog.
6. **IAM (WB-I,** `rules-iam`**).** For every policy, trust policy, binding and role assignment, compare the
   statements before and after; also check managed-policy attachments, access keys, Kubernetes
   role bindings and deleted organization policies, as the rule book lists. Report only what this plan introduces; something already there
   is WB-I000 (INFO). Infer the plan's own account from its ARNs, so same-account statements are
   not reported as cross-account.
7. **Cannot tell (WB-X).** If you cannot read or interpret a resource's change (an unfamiliar or
   malformed shape), do not let it pass silently: rate it as the rule book says, CRITICAL for a
   data store being deleted or replaced, HIGH for other data-store changes, MEDIUM otherwise. A
   value that is merely unknown until apply is not WB-X: follow what each rule says about it.

Verdict: **BLOCK** if any CRITICAL, **WARN** if any HIGH, **REVIEW** if any MEDIUM, otherwise
**OK**. Count findings before you write the verdict, and recount if you change one.

## 3. Write the review

Write for a human who is about to apply:

1. **Verdict line first**, exactly in this shape:
   `**Verdict: BLOCK** — 2 to add, 1 to change, 1 to destroy, 1 to replace — <one sentence why>.`
2. **What breaks.** For each CRITICAL and HIGH finding, say what the person would actually
   observe: "the production Postgres instance is destroyed and recreated empty, with no final
   snapshot", "port 22 becomes reachable from the whole internet", "any AWS account could assume
   this role". Give the rule ID, the resource address and the attribute that causes it.
3. **The fix**, as a snippet the person can paste, adapted to their addresses, from
   `references/fix-playbook.md`. When a delete looks like a rename, give the exact `moved` block
   and ask whether that was the intent rather than assuming.
4. **Medium and low findings** in a short list; info findings in one line.
5. **What else changes**: the creates and in-place updates that raised no findings, grouped by
   action, at most 12 addresses per group then a count, so the reader knows the whole plan was read.
6. **Before you apply**: the checks that matter for this plan (backup taken and restore tested,
   dependents notified, maintenance window, correct workspace and backend).
7. **Apply status**: say which saved plan file the verdict covers. For BLOCK say plainly that you
   will not apply it unless the user accepts the critical findings in their own words, or runs
   `/whatbreaks:approve <plan-file>`.

For OK with few changes keep the whole review under about 15 lines. Keep judgement honest: OK
means the rules found nothing critical, high, or medium; it does not certify that the change is
correct. If something looks odd but no rule fired (an unexpected provider, a change in a module
nobody touched, many unknown values), say so.

## 4. When the user asks you to apply

Treat any request to apply or destroy with Terraform, OpenTofu or Terragrunt as a request to
review first.

- Apply only a **saved plan file** that was reviewed in this conversation, and only that file,
  named plainly (never through a variable). Never apply without a saved plan, and never add an
  option that skips Terraform's own confirmation unless the user asks for it after the review.
- **The review belongs to the file as it was.** If any plan has been written to that path since the
  review, or the JSON you reviewed was not rendered from it after its last plan, the review and any
  approval are void: review again. A review of pasted text covers no plan file.
- OK, REVIEW or WARN: give the review, then apply the saved file if the user still wants it.
- BLOCK: do not apply. Restate the critical findings and wait until the user accepts them in their
  own words in this conversation, or runs `/whatbreaks:approve <plan-file>`. A general "apply it"
  given before the findings were shown does not count. Never write an approval line yourself
  unless the user has accepted the findings in their own words.
- To destroy, never use the destroy command directly: save a destroy plan, review it (normally
  BLOCK), and apply that file only after it is accepted.
- With Terragrunt, review and apply one module at a time, never all modules in one step.
- Never run a command that writes a plan and applies it in the same step.

## 5. Sensitive data

The plan may contain secrets and identifiers. Never quote a value whose path is marked in
`before_sensitive` or `after_sensitive`; report the finding without the value. The JSON rendering
holds every value in clear text, including the ones marked sensitive: tell the user to keep it
out of version control and delete it when done. If they want to share a plan elsewhere (a ticket,
a chat), suggest removing the `configuration`, `planned_values` and `prior_state` sections and
masking account IDs first.

## References

- `rules` — ground rules, verdict, ordering, WB-X; and which file holds each family
- `rules-destructive` (WB-P, WB-D), `rules-safety` (WB-S), `rules-exposure` (WB-N), `rules-iam`
  (WB-I) — each rule's trigger, severity, false-alarm guards and fix
- `references/resource-catalog.md` — resource tiers on delete or replace, ports, escalation actions, broad roles
- `references/reading-a-plan.md` — plan JSON keys, action reasons, plan text phrases, severity table
- `references/fix-playbook.md` — `moved` / `removed` / `lifecycle` snippets, protection flags, network and IAM fixes, the safe apply workflow

All reference files are Markdown files in `references/`.
