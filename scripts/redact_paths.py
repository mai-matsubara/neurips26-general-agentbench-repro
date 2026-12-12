"""Replace the author's absolute local paths in saved logs/outputs with placeholders.

Only path strings change (no rewards, messages or numbers):
  <repo checkout path>  -> <REPO>
  <home directory>      -> <HOME>
  <local user name>     -> <USER>
Idempotent. Run from the repository root:  python3 -I scripts/redact_paths.py [--check]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")
USER = os.path.basename(HOME)
PAIRS = [(ROOT, "<REPO>"), (HOME, "<HOME>"), (USER, "<USER>")]
DIRS = ["results", "spike", "scripts", "space", "submission"]
SKIP = {os.path.join(ROOT, "results", "patched_tree"), os.path.join(ROOT, "submission", "agent_trace")}
EXT = {".json", ".jsonl", ".log", ".md", ".txt", ".out", ".sh", ".py", ".patch", ".html", ".js", ".yaml", ".csv"}

check = "--check" in sys.argv
hits = 0
for d in DIRS:
    for dp, dns, fns in os.walk(os.path.join(ROOT, d)):
        if any(dp.startswith(s) for s in SKIP):
            dns[:] = []
            continue
        for fn in fns:
            p = os.path.join(dp, fn)
            if os.path.islink(p) or os.path.splitext(fn)[1] not in EXT or fn == "redact_paths.py":
                continue
            try:
                s = open(p, encoding="utf-8").read()
            except UnicodeDecodeError:
                continue
            t = s
            for a, b in PAIRS:
                t = t.replace(a, b)
            if t != s:
                hits += 1
                print(("would redact " if check else "redacted ") + os.path.relpath(p, ROOT))
                if not check:
                    open(p, "w", encoding="utf-8").write(t)
print(f"{hits} files {'contain' if check else 'changed'}")
sys.exit(1 if (check and hits) else 0)
