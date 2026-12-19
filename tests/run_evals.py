#!/usr/bin/env python3
"""Run the WhatBreaks eval suite with plain `claude -p` (headless mode).

A stand-in for `claude plugin eval` while that command is in early access. It reads the same
files: evals/<case>/prompt.md (front matter + the prompt), evals/<case>/resources/, and
evals/<case>/graders/*.md (regex, tool_used, llm). Each case runs in two arms:

  with     the plugin loaded with --plugin-dir
  without  no plugin skills (--disable-slash-commands), as a baseline

Graders:
  regex      pattern searched in Claude's last message (match: not_contains inverts it)
  tool_used  a tool call with that name whose JSON input matches input_match
             (with-only: it shows whether the skill fired, and does not count toward the score)
  llm        the rubric judged by a second `claude -p` call (default model: haiku)

Usage (Windows cmd or any shell), from the plugin root:
  python tests/run_evals.py . --tag smoke
  python tests/run_evals.py . --model claude-opus-5-5 --max-cost-usd 25
  python tests/run_evals.py . --regrade evals/results-cli/<run> --judge-model sonnet

Standard library only. Results go to <plugin>/evals/results-cli/<timestamp>/.
"""

import argparse
import datetime as dt
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

DEFAULT_GRANTS = ["Write", "Bash(python3:*)", "Bash(python:*)", "Bash(py:*)"]


# ---------------------------------------------------------------- reading the suite
def split_front_matter(text):
    """Return (dict, body) for a file that starts with --- front matter ---."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end < 0:
        return {}, text
    head, body = text[3:end], text[end + 4:]
    return parse_simple_yaml(head), body.lstrip("\n")


def parse_simple_yaml(head):
    """Enough YAML for these files: key: value, quoted strings, [a, b] lists."""
    out = {}
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        out[key.strip()] = parse_scalar(val.strip())
    return out


def parse_scalar(val):
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        return [parse_scalar(x.strip()) for x in split_list(inner)] if inner else []
    if len(val) >= 2 and val[0] == val[-1] == '"':
        return json.loads(val)            # YAML double quotes escape like JSON here
    if len(val) >= 2 and val[0] == val[-1] == "'":
        return val[1:-1].replace("''", "'")
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def split_list(s):
    items, cur, q = [], "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            cur += ch
        elif ch == ",":
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return items


def load_cases(plugin, eval_dir, tags, name_glob):
    root = os.path.join(plugin, eval_dir)
    cases = []
    for name in sorted(os.listdir(root)):
        cdir = os.path.join(root, name)
        pfile = os.path.join(cdir, "prompt.md")
        if not os.path.isfile(pfile):
            continue
        with open(pfile, encoding="utf-8") as f:
            meta, prompt = split_front_matter(f.read())
        if tags and not set(tags) & set(meta.get("tags", [])):
            continue
        if name_glob and not fnmatch.fnmatch(name, name_glob):
            continue
        graders = []
        gdir = os.path.join(cdir, "graders")
        for g in sorted(os.listdir(gdir)) if os.path.isdir(gdir) else []:
            with open(os.path.join(gdir, g), encoding="utf-8") as f:
                gmeta, gbody = split_front_matter(f.read())
            gmeta["name"] = os.path.splitext(g)[0]
            gmeta["body"] = gbody.strip()
            graders.append(gmeta)
        cases.append({"name": name, "dir": cdir, "meta": meta, "prompt": prompt, "graders": graders})
    return cases


# ---------------------------------------------------------------- running claude
def find_claude():
    exe = shutil.which("claude")
    if not exe:
        sys.exit("Could not find `claude` on PATH. Install Claude Code and sign in first.")
    return exe


def run_claude(exe, args, stdin_text, cwd, timeout):
    t0 = time.time()
    try:
        proc = subprocess.run([exe] + args, input=stdin_text.encode("utf-8"), cwd=cwd,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
        out, err, rc = proc.stdout.decode("utf-8", "replace"), proc.stderr.decode("utf-8", "replace"), proc.returncode
    except subprocess.TimeoutExpired as e:
        out = (e.stdout or b"").decode("utf-8", "replace")
        err, rc = "timeout", -1
    return out, err, rc, time.time() - t0


def parse_stream(out):
    """From stream-json output: the tool calls, the final text, the cost."""
    tools, final, cost, texts, error = [], "", 0.0, [], ""
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "assistant":
            for item in (ev.get("message") or {}).get("content") or []:
                if item.get("type") == "tool_use":
                    tools.append({"name": item.get("name"), "input": item.get("input")})
                elif item.get("type") == "text":
                    texts.append(item.get("text") or "")
        elif ev.get("type") == "result":
            if ev.get("is_error"):
                error = ev.get("result") or ev.get("subtype") or "error"
            else:
                final = ev.get("result") or ""
            cost = float(ev.get("total_cost_usd") or ev.get("cost_usd") or 0.0)
    if not final and texts and not error:
        final = texts[-1]
    return tools, final, cost, error


# ---------------------------------------------------------------- grading
def grade_regex(g, last):
    flags = re.I if "i" in str(g.get("flags", "")) else 0
    found = re.search(g["pattern"], last, flags) is not None
    return (not found) if g.get("match") == "not_contains" else found


def grade_tool(g, tools):
    for t in tools:
        if t["name"] != g.get("tool"):
            continue
        if not g.get("input_match") or re.search(g["input_match"], json.dumps(t["input"])):
            return True
    return False


JUDGE_PROMPT = """You are grading one reply from an AI assistant against a rubric.

RUBRIC:
{rubric}

REPLY TO GRADE:
<<<
{reply}
>>>

Answer on the first line with exactly PASS or FAIL, then one short sentence giving the reason."""


def grade_llm(exe, g, last, judge_model, timeout=180):
    if not last.strip():
        return False, "empty reply", 0.0
    args = ["-p", "--model", judge_model, "--output-format", "json", "--tools", "",
            "--disable-slash-commands", "--no-session-persistence"]
    out, err, rc, _ = run_claude(exe, args, JUDGE_PROMPT.format(rubric=g["body"], reply=last),
                                 tempfile.gettempdir(), timeout)
    try:
        data = json.loads(out)
        text, cost = data.get("result") or "", float(data.get("total_cost_usd") or 0.0)
    except ValueError:
        return False, "judge error: " + (err or out)[:200], 0.0
    first = text.strip().split()[0].upper().strip("*:.") if text.strip() else ""
    return first == "PASS", text.strip()[:300], cost


def grade_all(exe, case, tools, last, judge_model):
    """Apply every grader of a case to one reply. Returns (results, scored, passed, judge_cost)."""
    results, scored, passed, jtotal = [], 0, 0, 0.0
    for g in case["graders"]:
        gtype, detail = g.get("type"), ""
        if gtype == "regex":
            ok = grade_regex(g, last)
        elif gtype == "tool_used":
            ok = grade_tool(g, tools)
        elif gtype == "llm":
            ok, detail, jcost = grade_llm(exe, g, last, judge_model)
            jtotal += jcost
        else:
            ok, detail = False, "unknown grader type %r" % gtype
        counts = not (gtype == "tool_used" and g.get("tool") == "Skill")   # with-only indicator
        if counts:
            scored += 1
            passed += ok
        results.append({"grader": g["name"], "type": gtype, "pass": bool(ok), "counts": counts, "detail": detail})
    return results, scored, passed, jtotal


# ---------------------------------------------------------------- one case, one arm
def run_case(exe, plugin, case, arm, args, outdir, run_no):
    meta = case["meta"]
    work = tempfile.mkdtemp(prefix="wb-eval-")
    res_src = os.path.join(case["dir"], "resources")
    cargs = ["-p", "--output-format", "stream-json", "--verbose", "--no-session-persistence"]
    if os.path.isdir(res_src):
        res_dst = os.path.join(work, "resources")
        shutil.copytree(res_src, res_dst)
        cargs += ["--add-dir", res_dst]
    builtin = [t for t in meta.get("allowed_tools", ["Read", "Glob", "Grep", "Skill"])]
    if arm == "without":
        builtin = [t for t in builtin if t != "Skill"]
        cargs += ["--disable-slash-commands"]
    else:
        cargs += ["--plugin-dir", plugin]
    cargs += ["--tools", ",".join(builtin)]
    grants = ["Read", "Glob", "Grep"] + (["Skill"] if arm == "with" else [])
    for gr in args.allow_tools:
        base = gr.split("(")[0]
        if base in builtin:
            grants.append(gr)
    cargs += ["--allowedTools"] + grants
    if args.model:
        cargs += ["--model", args.model]
    timeout = int(meta.get("timeout_seconds", 600))
    out, err, rc, secs = run_claude(exe, cargs, case["prompt"], work, timeout)
    shutil.rmtree(work, ignore_errors=True)

    tag = "%s.%s.run%d" % (case["name"], arm, run_no)
    with open(os.path.join(outdir, tag + ".jsonl"), "w", encoding="utf-8") as f:
        f.write(out)
    if err.strip():
        with open(os.path.join(outdir, tag + ".stderr.txt"), "w", encoding="utf-8") as f:
            f.write(err)

    tools, last, cost, run_error = parse_stream(out)
    if run_error or not last.strip():
        msg = (run_error or err.strip() or out.strip() or "no output").splitlines()
        print("  ! %s/%s: claude exited %s with no reply: %s" % (case["name"], arm, rc, " | ".join(msg[:3])[:300]))
    results, scored, passed, jcost = grade_all(exe, case, tools, last, args.judge_model)
    cost += jcost
    return {"case": case["name"], "arm": arm, "run": run_no, "exit": rc, "seconds": round(secs, 1),
            "cost_usd": round(cost, 4), "score": round(passed / scored, 3) if scored else 0.0,
            "skill_fired": any(r["pass"] for r in results if not r["counts"]),
            "error": run_error, "graders": results, "last_message": last[:4000]}


# ---------------------------------------------------------------- re-grade saved replies
def regrade(exe, plugin, args):
    """Grade the saved transcripts in a results folder again, with the current graders and judge."""
    src = os.path.abspath(args.regrade)
    cases = {c["name"]: c for c in load_cases(plugin, args.eval_dir, [], None)}
    files = sorted(f for f in os.listdir(src) if f.endswith(".jsonl"))
    if not files:
        sys.exit("No .jsonl transcripts in %s" % src)
    print("Re-grading %d saved replies from %s with judge %s" % (len(files), src, args.judge_model))
    runs, spent = [], 0.0
    for f in files:
        name, arm, run_tag = f[:-len(".jsonl")].rsplit(".", 2)
        if name not in cases:
            print("  skip %s: no such case" % f)
            continue
        with open(os.path.join(src, f), encoding="utf-8") as fh:
            tools, last, cost, run_error = parse_stream(fh.read())
        results, scored, passed, jcost = grade_all(exe, cases[name], tools, last, args.judge_model)
        spent += jcost
        res = {"case": name, "arm": arm, "run": int(run_tag.replace("run", "") or 1), "error": run_error,
               "score": round(passed / scored, 3) if scored else 0.0,
               "skill_fired": any(r["pass"] for r in results if not r["counts"]),
               "judge_cost_usd": round(jcost, 4), "graders": results}
        runs.append(res)
        fails = [g["grader"] for g in results if g["counts"] and not g["pass"]]
        print("%-28s %-8s %s  score %.2f%s" % (name, arm, run_tag, res["score"], ("  FAIL: " + ", ".join(fails)) if fails else ""))
    summary = {"regraded_from": src, "judge_model": args.judge_model, "judge_cost_usd": round(spent, 3), "arms": {}}
    for arm in sorted(set(x["arm"] for x in runs)):
        rs = [x for x in runs if x["arm"] == arm]
        summary["arms"][arm] = {"runs": len(rs), "mean_score": round(sum(x["score"] for x in rs) / len(rs), 3),
                                "cases_all_pass": sum(1 for x in rs if x["score"] == 1.0)}
    out = os.path.join(src, "regrade-%s-%s.json" % (re.sub(r"[^A-Za-z0-9.-]", "_", args.judge_model),
                                                     dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"summary": summary, "runs": runs}, fh, indent=2)
    print("\nSummary:")
    print(json.dumps(summary, indent=2))
    print("Saved to %s" % out)
    return 0


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Run the WhatBreaks eval suite with claude -p.")
    ap.add_argument("plugin", help="path to the plugin folder (the clone)")
    ap.add_argument("--eval-dir", default="evals")
    ap.add_argument("--tag", action="append", default=[], help="only cases with this tag (repeatable)")
    ap.add_argument("--case", help="only cases whose name matches this glob")
    ap.add_argument("--arm", choices=["both", "with", "without"], default="both")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--model", help="model for the reviewed runs (default: your Claude Code default)")
    ap.add_argument("--judge-model", default="haiku")
    ap.add_argument("--allow-tools", nargs="*", default=DEFAULT_GRANTS)
    ap.add_argument("--max-cost-usd", type=float, default=None)
    ap.add_argument("--regrade", metavar="RESULTS_DIR",
                    help="grade the saved replies in this results folder again (no new Claude runs)")
    args = ap.parse_args()

    exe = find_claude()
    plugin = os.path.abspath(args.plugin)
    if args.regrade:
        return regrade(exe, plugin, args)
    cases = load_cases(plugin, args.eval_dir, args.tag, args.case)
    if not cases:
        sys.exit("No cases matched.")
    arms = ["with", "without"] if args.arm == "both" else [args.arm]
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    outdir = os.path.join(plugin, args.eval_dir, "results-cli", stamp)
    os.makedirs(outdir, exist_ok=True)
    print("%d cases x %d arm(s) x %d run(s); results in %s" % (len(cases), len(arms), args.runs, outdir))

    all_runs, spent = [], 0.0
    for case in cases:
        for arm in arms:
            for r in range(1, args.runs + 1):
                if args.max_cost_usd is not None and spent >= args.max_cost_usd:
                    print("Cost ceiling reached ($%.2f); stopping." % spent)
                    break
                res = run_case(exe, plugin, case, arm, args, outdir, r)
                if (res["error"] or not res["last_message"].strip()) and len(all_runs) == 0:
                    print("The first run produced no reply; fix the error above before running the rest.")
                    return 1
                spent += res["cost_usd"]
                all_runs.append(res)
                fails = [g["grader"] for g in res["graders"] if g["counts"] and not g["pass"]]
                print("%-28s %-8s run%d  score %.2f  skill %-3s  %5.0fs  $%.3f%s" % (
                    case["name"], arm, r, res["score"], "yes" if res["skill_fired"] else "no",
                    res["seconds"], res["cost_usd"], ("  FAIL: " + ", ".join(fails)) if fails else ""))

    def mean(xs):
        return round(sum(xs) / len(xs), 3) if xs else None
    summary = {"when": stamp, "plugin": plugin, "cases": len(cases), "runs_per_case": args.runs,
               "total_cost_usd": round(spent, 3), "arms": {}}
    for arm in arms:
        rs = [x for x in all_runs if x["arm"] == arm]
        summary["arms"][arm] = {
            "runs": len(rs),
            "mean_score": mean([x["score"] for x in rs]),
            "cases_all_pass": sum(1 for x in rs if x["score"] == 1.0),
            "skill_fired_rate": mean([1.0 if x["skill_fired"] else 0.0 for x in rs]) if arm == "with" else None,
            "mean_seconds": mean([x["seconds"] for x in rs]),
        }
    with open(os.path.join(outdir, "aggregate-result.json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "runs": all_runs}, f, indent=2)
    print("\nSummary:")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
