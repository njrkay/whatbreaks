#!/usr/bin/env python3
"""Run hooks/apply-gate.sh once with a synthetic PreToolUse payload and time it.

Usage: printf '%s' "$command" | python3 tests/run_hook.py HOOK CWD

Prints one line, `<decision> <seconds>`, where decision is deny, allow,
deny-but-exit-N, allow-but-exit-N, stdout-output, or timeout. The hook inherits this
process's environment unchanged (the suite sets a restricted PATH on the python
invocation itself to exercise the paths without jq). A valid deny is exit status 2 with a
reason on stderr; an allow is exit status 0 with nothing on stderr. The hook must never
write to stdout (that is where a hook could approve a call), so any stdout output fails.
"""

import json
import os
import subprocess
import sys
import time


def main() -> int:
    hook, cwd = sys.argv[1], sys.argv[2]
    command = sys.stdin.read()
    payload = json.dumps({
        "session_id": "s", "hook_event_name": "PreToolUse", "tool_name": "Bash",
        "cwd": cwd, "tool_input": {"command": command},
    })
    t0 = time.time()
    try:
        proc = subprocess.run([os.environ.get("HOOK_BASH") or "bash", hook], input=payload.encode("utf-8"),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
    except subprocess.TimeoutExpired:
        print("timeout %.2f" % (time.time() - t0))
        return 0
    secs = time.time() - t0
    out = proc.stdout.decode("utf-8", "replace").strip()
    err = proc.stderr.decode("utf-8", "replace").strip()
    if out:
        print("stdout-output %.2f" % secs)
        return 0
    if err:
        verdict = "deny" if proc.returncode == 2 else "deny-but-exit-%d" % proc.returncode
    else:
        verdict = "allow" if proc.returncode == 0 else "allow-but-exit-%d" % proc.returncode
    print("%s %.2f" % (verdict, secs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
