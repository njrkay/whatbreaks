# WhatBreaks

**Risk review for Terraform and OpenTofu plans, before you apply.**

WhatBreaks reads a plan and tells you what the apply would actually do to your infrastructure:
what gets destroyed or replaced (and whether that loses data), what becomes reachable from the
internet, which safety mechanisms are switched off, and which IAM changes hand out more power than
they should. Every finding is ranked by severity, carries a rule ID, and comes with a concrete fix.
The review ends in one verdict: **BLOCK**, **WARN**, **REVIEW** or **OK**.

It works for any provider. AWS, Google Cloud, Azure, Kubernetes, and Helm resources are
catalogued; unknown providers are rated by heuristics. OpenTofu and Terragrunt are supported.

> Terraform is a trademark of HashiCorp, Inc. OpenTofu and Terragrunt are trademarks of their
> respective owners. This is an independent project, not affiliated with HashiCorp, the OpenTofu
> project, Gruntwork, or Anthropic.

## Two editions

| | Directory edition (`main` branch) | Full edition (`full-edition` branch) |
|---|---|---|
| Where | Claude directory: chat, Cowork, Claude Code | From the GitHub repository |
| Rules | Claude applies the WhatBreaks rule book (the `rules` files in the review skill's references) | The same rules, run by a deterministic analyzer |
| Apply protection | Claude is instructed not to apply a BLOCK plan until you accept the findings | A gate in Claude Code that denies apply until the exact plan file was reviewed |
| Contents | Markdown only | Skills, analyzer, apply gate, tests, evals |

Both editions share the rule IDs, tiers, verdicts and fixes, so a finding means the same thing in
either. The full edition is the one to use in CI or when you want the guarantee of code rather
than instructions.

## What it looks for

- **Destructive changes (WB-D)** — every delete and replace, rated by what the resource type holds
  (data → CRITICAL, live endpoint or control → HIGH, unknown or a sub-resource → MEDIUM, revisioned
  → MEDIUM on delete and LOW on replace, stateless → LOW), with Terraform's own reason decoded: ForceNew attribute, taint, a requested
  replacement, a resource removed from configuration, a `count`/`for_each` index shift, a removed
  module. A delete paired with a matching create of the same type is reported as a probable rename
  with the exact `moved` block.
- **Safety mechanisms weakened (WB-S)** — `deletion_protection`, `skip_final_snapshot`,
  `force_destroy`, backup retention, point-in-time recovery, versioning and public-access-block
  settings, encryption, logging and audit controls, KMS deletion windows, permissions boundaries,
  minimum TLS, secret recovery windows, major database upgrades applied immediately, services
  scaled to zero.
- **Network exposure (WB-N)** — firewall, security group and NSG rules opened to the internet
  (admin and database ports CRITICAL, other ports HIGH, 80/443 LOW), public databases and buckets,
  functions without auth, public cluster endpoints, external IPs, internet-facing load balancers,
  repositories made public. Any public range of /8 or wider (IPv6 /16 or wider) counts as open, so
  `0.0.0.0/0` split into halves is caught; private ranges such as the RFC 1918 blocks are not.
- **IAM widening (WB-I)** — wildcard actions and resources, `NotAction` / `NotPrincipal`, privilege
  escalation, trust policies anyone can assume, public resource policies, admin roles and
  bindings, static credentials. Pre-existing issues are reported apart from ones this plan adds.
- **Plan level (WB-P)** — errored and partial plans, destroy plans, large blast radius, drift,
  imports. A resource that cannot be evaluated is never passed silently (WB-X).

## Use it

Ask in any Claude app where the plugin is enabled:

1. "Here's my plan JSON — is it safe to apply?"
2. "What breaks if I apply this? It says 2 to destroy and I only changed a tag."
3. "Review tfplan before I apply it to prod."
4. "Why does this plan want to replace the RDS instance, and how do I stop it?"
5. "Which of these security group changes open something to the internet?"

Or use the commands: `/whatbreaks:review [plan-file | plan.json]` and, after a BLOCK verdict you
have decided to accept, `/whatbreaks:approve <plan-file>`.

The best input is the JSON rendering of a saved plan. It holds every value in clear text,
including the ones Terraform marks sensitive, so keep it out of version control and delete it when
done. Pasted plan text works too, with less detail.

## Limits

- The directory edition is instructions to Claude, not code: it is careful and consistent, but it
  is not a security boundary. Use the full edition where you need enforcement.
- OK means the rules found nothing critical, high, or medium; it does not mean the change is
  correct.
- Very large plans are read in slices, which takes longer.

## Privacy

WhatBreaks contains no code, has no telemetry and no service of its own. When you ask it to produce or
apply a plan, Claude runs Terraform on your machine like any other command, so your own permission
settings decide whether you are asked first. See `PRIVACY.md`.

## License

MIT, see `LICENSE`. Issues and questions: the repository's issue tracker.
