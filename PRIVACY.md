# Privacy

WhatBreaks collects nothing. The directory edition ships no code: it is instructions that tell
Claude how to review a plan, and, when you ask, how to produce or apply one with your approval. There is no telemetry, no account, and no service behind it.

## What it reads

- The Terraform / OpenTofu / Terragrunt plan you give it: the JSON rendering of a saved plan, or
  plan text you paste.

## What it writes

- Nothing of its own. If you ask Claude to produce a plan for you, the plan file and its JSON
  rendering are written where you choose. The JSON holds your plan's values in clear text, exactly
  as Terraform prints them: keep it out of version control and delete it when done.

## What leaves your machine

Nothing, from the plugin. Two things outside it do what they always do:

- If you ask Claude to run Terraform for you, Terraform talks to your state backend and providers
  with your existing configuration, exactly as it would from your own terminal.
- A plan you paste or upload into a Claude conversation is processed by Claude under Anthropic's
  privacy policy.

## Sensitive values

The review never quotes a value the plan marks as sensitive; findings on such attributes are
reported without their values.

## Contact

Questions or concerns: open an issue in the WhatBreaks repository on GitHub.
