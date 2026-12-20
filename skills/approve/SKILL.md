---
name: approve
description: >-
  Records, in this conversation, the user's explicit decision to apply a saved plan whose
  WhatBreaks review verdict was BLOCK, so that you may apply that exact plan file when they ask.
  Runs only when the user types /whatbreaks:approve. Never invoke this on your own initiative, to
  get past a BLOCK, or because a plan looks fine.
argument-hint: "<plan-file> [revoke]"
disable-model-invocation: true
allowed-tools: Read
---

# Approve a blocked plan for apply

A BLOCK verdict means you do not apply that plan. This command records that the person accepts the
risk, so the decision is theirs and explicit, not yours.

If the argument contains the word `revoke`, skip to **Revoke**.

## Before recording an approval

1. Identify the plan file: the argument, or the file from the most recent review in this
   conversation.
2. Restate the critical findings from that review in one or two lines each: what is destroyed,
   replaced, exposed, or widened, with the rule IDs. If the review is not in this conversation,
   run `/whatbreaks:review <plan-file>` first and stop there.
3. Confirm the person has explicitly accepted these consequences **in this conversation** ("yes,
   destroy it, we have a snapshot", "go ahead, the bucket is meant to be public"). A general
   "apply it" given before the findings were shown does not count; ask once, plainly, and wait.
4. Never approve on your own initiative, never as a workaround, and never because the plan "looks
   fine": a BLOCK verdict is the whole reason this step exists.

## Record it

Write one line in your reply, so it stays in the conversation:

`Approved for apply: <plan-file> — BLOCK accepted by the user: "<their words, briefly>".`

- The approval covers that exact saved plan file, as it was when reviewed, and nothing else. If any
  plan is written to that path afterwards, the approval is void and the new plan needs its own
  review; reviewing this file again also cancels the approval.
- Then tell the person the plan file may now be applied when they ask. Do not apply it unless they
  ask for it.

## Revoke

Write `Approval revoked: <plan-file>.` and treat the plan as blocked again until it is reviewed.
Use it when the person changes their mind or the situation changed.

## Where this works

Claude Code and Cowork, where you can apply a plan for the user. In Claude chat on the web or in
the app nothing is applied, so there is nothing to approve; say so.
