"""Make a publishable copy of Claude Code session traces: remove keys and personal data only.

Nothing is summarised or rewritten. Every line stays a JSON object in the original order with
its original fields. Only these changes are made:
  1. secrets: the local HF tokens (HF_*TOKEN in .env, never printed) and any hf_/sk- style key -> <SECRET>
  2. e-mail addresses -> <EMAIL> (kept: synthetic tau2 addresses at example.com, noreply@anthropic.com)
  3. local paths and user name: home directory -> <HOME>, local user name -> <USER>
  4. names of the author's unrelated private projects/pseudonyms (from the global agent config the
     harness injects; listed in a local gitignored file) -> <PRIVATE>
  5. results of personal-account connector tools (Gmail, Google Docs/Drive/Calendar/Sheets/Slides,
     Linear), in the tool_result block and its toolUseResult / mcpMeta copies
     -> "[REDACTED: personal account content removed]" (the call itself is kept); any other line
     in any session that quotes that content (e.g. a later grep over the trace) is replaced by
     "[REDACTED line: personal account content]"

  python3 -I scripts/scrub_trace.py <out_dir> <session.jsonl> [...] [--public <public_text_file> ...]
Writes the scrubbed files plus <out_dir>/redactions.json (counts per file and category).
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")
USER = os.path.basename(HOME)


def read_env_tokens():
    p = os.path.join(ROOT, ".env")
    if not os.path.exists(p):
        return []
    out = []
    for line in open(p):
        k, _, v = line.strip().partition("=")
        if k.startswith("HF_") and k.endswith("TOKEN"):
            v = v.strip().strip('"').strip("'")
            if v:
                out.append(v)
    return out


TOKENS = read_env_tokens()
KEY_RE = re.compile(r"\b(?:hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
KEEP_EMAIL = re.compile(r"(@example\.com$|^noreply@anthropic\.com$)", re.I)
# Names of the author's unrelated private projects / pseudonyms live in a local, gitignored file
# (.scrub_private_terms: one term per line, "re:" prefix for a regex), so this public script
# does not itself disclose them.
def load_terms():
    p = os.path.join(ROOT, ".scrub_private_terms")
    out = []
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            out.append(re.compile(line[3:]) if line.startswith("re:") else re.compile(re.escape(line)))
    return out


PRIVATE_TERMS = load_terms()
PERSONAL_TOOL = re.compile(
    r"^mcp__(b8b92f22|972678e7|7eaa612e|75e68788|b88fef5a|c350ee52|5a4ad4e9)[-0-9a-f]*__")


PERSONAL_RE = None  # built in main() from the personal tool results found in the inputs
PUBLIC_REFS = []    # files of public text (--public <file>), used to avoid redacting public content


def drop_personal_lines(s, c):
    if PERSONAL_RE is None or not PERSONAL_RE.search(s):
        return s
    out = []
    for ln in s.split("\n"):
        if PERSONAL_RE.search(ln):
            c["personal_content_line"] += 1
            out.append("[REDACTED line: personal account content]")
        else:
            out.append(ln)
    return "\n".join(out)


def scrub_text(s, c):
    s = drop_personal_lines(s, c)
    for tok in TOKENS:
        if tok in s:
            c["secret"] += s.count(tok)
            s = s.replace(tok, "<SECRET>")
    s, n = KEY_RE.subn("<SECRET>", s)
    c["secret"] += n

    def em(m):
        if KEEP_EMAIL.search(m.group(0)):
            return m.group(0)
        c["email"] += 1
        return "<EMAIL>"
    s = EMAIL_RE.sub(em, s)
    for a, b, k in ((HOME, "<HOME>", "home_path"), (USER, "<USER>", "user_name")):
        n = s.count(a)
        if n:
            c[k] += n
            s = s.replace(a, b)
    for t in PRIVATE_TERMS:
        s, n = t.subn("<PRIVATE>", s)
        c["private_project_name"] += n
    return s


def walk(o, c):
    if isinstance(o, str):
        return scrub_text(o, c)
    if isinstance(o, list):
        return [walk(x, c) for x in o]
    if isinstance(o, dict):
        return {(scrub_text(k, c) if isinstance(k, str) else k): walk(v, c) for k, v in o.items()}
    return o


MARK = "[REDACTED: personal account content removed]"


def scrub_file(src, dst, report):
    c = collections.Counter()
    personal_ids = set()
    lines_in = lines_out = 0
    with open(src, encoding="utf-8") as fi, open(dst, "w", encoding="utf-8") as fo:
        for line in fi:
            lines_in += 1
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                fo.write(scrub_text(line, c))
                lines_out += 1
                continue
            msg = o.get("message") if isinstance(o, dict) else None
            content = msg.get("content") if isinstance(msg, dict) else None
            if isinstance(content, list):
                for b in content:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "tool_use" and PERSONAL_TOOL.match(b.get("name", "")):
                        personal_ids.add(b.get("id"))
                    if b.get("type") == "tool_result" and b.get("tool_use_id") in personal_ids:
                        b["content"] = MARK
                        c["personal_tool_result"] += 1
                        for k in ("toolUseResult", "mcpMeta"):
                            if k in o:
                                o[k] = MARK
            o = walk(o, c)
            fo.write(json.dumps(o, ensure_ascii=False, separators=(",", ":")) + "\n")
            lines_out += 1
    assert lines_in == lines_out
    report[os.path.relpath(dst, ROOT)] = {"source": os.path.basename(src).replace(USER, "<USER>"),
                                          "lines": lines_in, **dict(c)}


def leaves(o, acc):
    if isinstance(o, str):
        try:
            j = json.loads(o)
            if isinstance(j, (dict, list)):
                leaves(j, acc)
                return
        except (ValueError, TypeError):
            pass
        for piece in o.split("\n"):
            piece = piece.strip()
            if len(piece) >= 12:
                acc.add(piece)
    elif isinstance(o, list):
        for x in o:
            leaves(x, acc)
    elif isinstance(o, dict):
        for v in o.values():
            leaves(v, acc)


def collect_personal(paths):
    acc = set()
    for src in paths:
        ids = set()
        for line in open(src, encoding="utf-8"):
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = o.get("message") if isinstance(o, dict) else None
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_use" and PERSONAL_TOOL.match(b.get("name", "")):
                    ids.add(b.get("id"))
                if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("tool_use_id") in ids:
                    leaves(b.get("content"), acc)
                    leaves(o.get("toolUseResult"), acc)
                    leaves(o.get("mcpMeta"), acc)
    # keep only pieces that are not public: drop anything that also occurs in the given public
    # reference texts (subagent web-research traces, saved public pages)
    public = "".join(open(x, encoding="utf-8", errors="ignore").read() for x in PUBLIC_REFS)
    acc = {a for a in acc if a not in public and json.dumps(a, ensure_ascii=False)[1:-1] not in public}
    # the author's public name is not removed (the repository is published under it)
    try:
        import subprocess
        name = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True).stdout.strip()
        acc.discard(name)
    except OSError:
        pass
    variants = set()
    for a in acc:
        variants.add(a)
        variants.add(json.dumps(a, ensure_ascii=False)[1:-1])  # as it appears inside printed JSON
    return re.compile("|".join(re.escape(v) for v in sorted(variants, key=len, reverse=True))) if variants else None


if __name__ == "__main__":
    args = sys.argv[2:]
    while "--public" in args:
        i = args.index("--public")
        PUBLIC_REFS.append(args[i + 1])
        del args[i:i + 2]
    sys.argv = sys.argv[:2] + args
    out = sys.argv[1]
    PERSONAL_RE = collect_personal(args)
    os.makedirs(out, exist_ok=True)
    report = {}
    for src in sys.argv[2:]:
        rel = os.path.basename(src)
        parent = os.path.basename(os.path.dirname(src))
        if parent == "subagents":
            sess = os.path.basename(os.path.dirname(os.path.dirname(src)))
            os.makedirs(os.path.join(out, sess, "subagents"), exist_ok=True)
            dst = os.path.join(out, sess, "subagents", rel)
        else:
            dst = os.path.join(out, rel)
        scrub_file(src, dst, report)
    json.dump(report, open(os.path.join(out, "redactions.json"), "w"), indent=1)
    for k, v in report.items():
        print(k, v)
