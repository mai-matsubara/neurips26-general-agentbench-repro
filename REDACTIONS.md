# Redactions

This file lists what was removed before publishing. Removing keys and personal data is the only
change made: no results, rewards, messages or numbers were edited.

## Files in this Space / repository

`scripts/redact_paths.py` replaced the author's absolute local paths in the saved logs and outputs:

| Original | Replacement |
|---|---|
| absolute path of the local checkout | `<REPO>` |
| the local home directory (`/Users/<name>`) | `<HOME>` |
| the local account name | `<USER>` |

Replacements per folder (37 files, 562 replacements in total):

| Folder | Files | `<REPO>` | `<HOME>` | `<USER>` |
|---|---|---|---|---|
| `results/logs/` | 17 | 283 | 18 | 0 |
| `results/raw/fw0_seed300/` | 1 | 1 | 0 | 0 |
| `results/raw/fw0_seed301/` | 1 | 1 | 0 | 0 |
| `results/raw/fw0_seed302/` | 1 | 1 | 0 | 0 |
| `results/raw/fw0fix_seed300/` | 1 | 1 | 0 | 0 |
| `results/raw/g100_seed300/` | 1 | 1 | 0 | 0 |
| `results/raw/g100_seed301/` | 1 | 1 | 0 | 0 |
| `results/raw/g100_seed302/` | 1 | 1 | 0 | 0 |
| `results/raw/g100fix_seed300/` | 1 | 1 | 0 | 0 |
| `spike/` | 6 | 157 | 10 | 0 |
| `spike/runs/baseline/` | 2 | 25 | 2 | 0 |
| `spike/runs/general100/` | 2 | 30 | 2 | 0 |
| `spike/runs/generalall/` | 2 | 25 | 2 | 0 |

Also:

- `spike/run_spike.sh`: a comment `(/Users/.../neurlps-hf-2026)` became `(the repository root)`.
- Secrets: the form's regexes (HF, OpenAI, Anthropic, GitHub, AWS, Google, W&B, private keys) were run
  over **every** committed file: 0 matches. No vendor test fixtures with fake tokens are included
  (the upstream code is cloned by `scripts/setup.sh`, not committed).

**Kept on purpose.** The e-mail addresses still in `results/` (for example `sophia.silva@email.com`,
`yusuf.rossi@email.com`) are not real people. They are fictional customers of the tau2-bench
benchmark: the LLM user simulator makes them up during an episode, or they come from the
benchmark's synthetic database. They are left as they are so that the saved episodes can still
be re-scored exactly (`./run.sh replay`).

## Agent trace

See [`submission/agent_trace/REDACTIONS.md`](submission/agent_trace/REDACTIONS.md). It covers
keys, e-mail addresses, home paths, the account name, unrelated private project names, and
personal-account connector results.
