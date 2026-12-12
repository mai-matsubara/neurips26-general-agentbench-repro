# Submission checklist (NeurIPS 2026 × HF ML Intern Repro Hackathon)

The form is the Space `Neurips-2026-MLIntern-Repro/neurips26-submission-form`. The old
`ysharma/neurips26-repro-submit` was a test form that did not record submissions.
This list follows the form's own `checks.py` and `app.py` (read 2026-12-11).

Deadline: **Dec 13, 23:59 AoE**. Judges look at the Space as it was at the last submission.

**Layout:** ONE public static Space that is both the reproduction and the explainer. Its root
`README.md` has the front matter (`sdk: static`, `app_file: space/index.html`), the results table,
the verdict, how to reproduce, and the empty author-written explainer section. The same tree is
mirrored to GitHub.

Legend: ✅ passes (checked locally) · ⏳ ready, needs publishing · ❌ not done · ❓ cannot check locally

## Hard checks (FAIL blocks the submission)

| Check (`checks.py`) | Status | Evidence |
|---|---|---|
| Space exists and is public | ⏳ | not created yet |
| `README.md` exists | ✅ | root `README.md` |
| Code: a code file other than `app.py`, preferably named `run*`/`reproduce*`/`eval*` | ✅ | `run.sh`, `results/run_main.sh`, `scripts/*.py` |
| Environment: `uv.lock` / `pyproject.toml` / pinned `requirements.txt` / Dockerfile | ✅ | `uv.lock` (a lock file, so PASS), `pyproject.toml`, `requirements.lock.txt` |
| Results: a markdown table in `README.md` with a separator row (a file alone is only a WARN) | ✅ | the "Results" table in the README (paper vs ours), plus `results.json` |
| Logs: `.log`/`.out`/`.err` files or a `logs/` folder, in the Space or in a dataset linked from the README | ✅ | `results/logs/*.log` (every run, failed episodes included), `spike/runs/*/run.log` |
| Secrets: regexes for HF, OpenAI, Anthropic, GitHub, AWS, Google, W&B, private keys | ✅ | the form's regexes run over **all 457** committed files: 0 matches. The form itself scans at most 400 files / 12 MB. No vendor fixtures with fake `hf_…` strings are copied (vendor code is cloned by `scripts/setup.sh`, not committed). |
| arXiv ID is on the claim list | ❓ | `2602.18998`; cannot check offline. Assumed from the planning session. |
| Verdict chosen, and "In your own words, explain the main takeaway" ≥ 20 characters | ❌ | **the author must write it** (agent-written answers are disqualified) |
| Agent trace: a public Hub dataset link | ⏳ | files ready in `submission/agent_trace/` (with a dataset card `README.md`) |

## Advice (WARN only)

| Check | Status | Note |
|---|---|---|
| Verdict also stated in the README, matching the form | ✅ | README: "**Verdict: verified.**" Choose **verified** in the form. |
| Personal data: e-mails and `/Users/<name>/` paths | ✅ for paths; ⚠ e-mails | 0 home-folder paths. 13 fictional customer e-mails remain in `results/` (tau2's simulated users, e.g. `sophia.silva@email.com`). Kept on purpose so episodes still re-score; explained in `REDACTIONS.md`. The form will WARN on them. |
| Results file: `results.json` (`claim_id`, `reported`, `measured`, `tolerance`, `entrypoint`, `hardware`, `runtime_min`) or `submission.yaml` with `schema: neurips26-repro/...` and `claims` | ✅ | both present. `results.json` has the flat shape plus `reported_baseline` / `measured_baseline` (B) next to `reported` / `measured` (G). `submission.yaml` has `schema: neurips26-repro/v1` + `claims`. |
| Exact environment (lock file or Dockerfile) | ✅ | `uv.lock`, checked with `uv sync --frozen --dry-run`: no changes against the env that was used |
| Raw trace `.jsonl` with tool calls, dataset tagged `format:agent-traces` | ⏳ | raw Claude Code `.jsonl` (detected as "Claude Code", has `tool_use`); the card has the tag. Re-export just before upload (the session is still running). |
| Commit authors (the form records them) | ⚠ | local commits use the author's personal e-mail. Change it before pushing (see STATUS). |

## Form fields

| Field | Value |
|---|---|
| Main Reproduction Space | the new Space URL (after publishing) |
| arXiv ID | `2602.18998` |
| Verdict | verified |
| Takeaway in your own words (20–2000 characters) | **author writes it** |
| Agent | Claude Code |
| Team | Solo |
| Ran on Modal | no |
| Agent trace | the trace dataset URL (after publishing) |
| Award category | Best explainer. Entry link = the same Space. |
| Notes | optional; draft in `submission/STATUS.md` (local only) |
| Agreement (everything incl. trace may be published, personal data removed) | the author ticks it after reviewing the trace |

## Explainer entry

| Requirement | Status | Note |
|---|---|---|
| Public, interactive, single page, static HTML, about one screen | ⏳ | `space/index.html`, one toggle. At 1280×860 the bug note is slightly below the fold. Example chips are a second, minor control. Dark mode not checked visually. |
| README section written by the author (why this concept / what was confusing / how the Space explains it) | ❌ | empty heading with `<!-- WRITTEN BY THE AUTHOR -->` in `README.md` |
