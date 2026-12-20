# Privacy

WhatBreaks has no server, account or telemetry, so its author receives none of your data. The
directory edition contains no code: it is instructions that tell Claude how to review a plan and,
when you ask, how to produce or apply one.

## What it reads

- The Terraform / OpenTofu / Terragrunt plan you give it: the JSON rendering of a saved plan, or
  plan text you paste.

## What it writes

- Nothing unless you ask. If you ask Claude to produce a plan, render it as JSON or make an
  indented copy of the JSON, those files are written where you approve. The JSON holds your plan's
  values in clear text, exactly as Terraform prints them: keep it out of version control and delete
  it when done.

## What leaves your machine

The plugin has no service of its own. Your plan still leaves your machine in two ways, as any
content does when you work with Claude:

- A plan you share with Claude, by pasting, uploading or letting Claude read a file, is processed
  by Claude in your conversation under Anthropic's privacy policy, like anything else you share.
- If you ask Claude to run Terraform for you, Terraform talks to your state backend and providers
  with your existing configuration, exactly as it would from your own terminal.

## Sensitive values

Claude is instructed never to quote a value the plan marks as sensitive; findings on such
attributes are reported without their values.

## Contact

Questions or concerns: open an issue in the WhatBreaks repository on GitHub.
