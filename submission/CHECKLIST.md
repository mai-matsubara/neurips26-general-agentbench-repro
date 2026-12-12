# Submission checklist (NeurIPS 2026 × HF ML Intern Repro Hackathon)

Source: the organisation page https://huggingface.co/Neurips-2026-MLIntern-Repro (read 2026-12-11).
The page `ysharma/neurips26-repro-submit` could not be read: it returns HTTP 401, and the built-in
browser is not allowed to open huggingface.co. The org page also says it was **an old test form
that did not record submissions**. The only real form is the Space
`Neurips-2026-MLIntern-Repro/neurips26-submission-form` (also an MCP server at
`https://neurips-2026-mlintern-repro-neurips26-submission-form.hf.space/gradio_api/mcp/`).
So the "Generate starter kit" output and the "Load" checker could not be inspected. The per-claim
folder layout and the exact `neurips26-repro/v1` fields are **unknown**.

Deadline: **Dec 13, 23:59 AoE**. Judges look at the Space as it was at the last submission.

Legend: ✅ met · ❌ not met · ❓ unknown · ⏳ ready locally, needs publishing (user's approval)

## Required: one public Space per paper, containing

| Item | Status | Where / note |
|---|---|---|
| Code: one script that runs the experiment end to end | ✅ | `run.sh` (`replay` offline, default; `full` re-runs everything with `HF_TOKEN`) + `scripts/setup.sh` |
| Environment: exact versions | ✅ | `uv.lock` (verified: `uv sync --frozen --dry-run` = "no changes" against the env that was used), `pyproject.toml`, `requirements.lock.txt` |
| Results: paper's number and ours | ✅ | `results.json`, `README.md`, `results/tables.md` |
| Logs: full output of every run, including failed runs | ✅ | `results/logs/` (console), `results/raw/` + `results/tau2_data_overlay/simulations/` (every episode, failures included), `spike/runs/` |
| Verdict with a short reason | ✅ | verified, in `README.md`, `results.json`, `submission.yaml` |
| Agent trace saved to a Hub dataset | ⏳ | scrubbed copy in `submission/agent_trace/` (not in git). Must be uploaded to a public dataset. |
| Everything public on the Hub (code, env, results, logs, trace) | ⏳ | nothing published yet |
| The Space is public | ⏳ | front matter is ready: root `README.md` (`sdk: static`, `app_file: space/index.html`) |

## Required to compete for any award

| Item | Status | Note |
|---|---|---|
| At least one build entry | ⏳ | Explainer: `space/index.html` (draft) |
| Explainer: public, interactive, single page, Gradio or static, about one screen | ⏳ | static HTML, one toggle. About one screen at 1280×860: the bug note is partly below the fold. Example chips are a second, minor control (remove them to be strict). Dark mode is written but **not visually checked** (the preview renders light only). |
| Explainer README: a section written by the author (why this concept, what was confusing, how the Space explains it) | ❌ | empty heading with `<!-- WRITTEN BY THE AUTHOR -->` in both `README.md` and `space/README.md`. **The user must write it.** |
| Submission form | ❌ | only through the new form. Not submitted (out of scope here). |
| Main takeaway in your own words (agent-written answers are disqualified) | ❌ | **the user must write it** |
| Agent used, Modal yes/no, trace link, entry links | ❌ | Claude Code (Claude Opus 5.5); Modal: no; the links exist only after publishing |

## Strongly recommended (the form shows these as advice)

| Item | Status | Note |
|---|---|---|
| `results.json` next to the README (`claim_id`, `reported`, `measured`, `tolerance`, `entrypoint`, `hardware`, `runtime_min`) | ✅ | all fields present, plus baseline/drop/scope/cost |
| `submission.yaml` with `schema: neurips26-repro/v1` | ❓ | written, but the field list is a guess (schema not readable) |
| Lockfile (`uv.lock`) or Dockerfile | ✅ | `uv.lock` |
| One entry point named in the README and in `results.json` | ✅ | `run.sh` |
| Raw agent trace in the Session Traces Format, dataset tagged `format:agent-traces` | ⏳ | Claude Code `.jsonl` is rendered natively, so no conversion is needed. Tag the dataset when uploading. |
| Per-claim folders (starter kit) | ❓ | starter kit not readable. One claim only; files are at the repository root. |

## Rules

| Rule | Status | Note |
|---|---|---|
| Paper is on the claim list, ≤ 5 papers per person | ❓ | assumed from the planning session; not re-checked here |
| Be honest about scale | ✅ | README "Scope and differences": 20/50 tasks, 245/301 tools, HF router, 1 run for the fixed conditions |
| Remove PII, tokens and keys (the form flags keys, tokens, e-mails, home folders) | ✅ (local) | logs: absolute paths replaced (`scripts/redact_paths.py --check` = 0). Token scan: 0 hits. Trace: see `submission/agent_trace/REDACTIONS.md`. Re-check after the final trace export. |
| Falsified claims need a script and a problem type | n/a | verdict is verified. The schema bug has a no-API repro anyway (`results/falsification.md`). |
| Changes after the deadline do not count | — | submit before Dec 13 23:59 AoE |
| Judges may re-run the code | ✅ | `./run.sh replay` runs offline in ~1.5 min after setup. `full` needs ~$7 of credit. |
