# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

ADK 2.15 evalsets for the researcher, judge and content builder of the sibling repo `xbill9/multi-agent-loop`. Results and findings: `NOTES.md`.

## Commands

`make check` (offline: ruff, evalsets validated against ADK's `EvalSet`/`EvalConfig`, unit tests). `make eval` (live, Vertex AI via ADC); `make eval BACKEND=gemini` uses the Gemini API key in `~/gemini.key` (this workstation's ADC needs `gcloud auth application-default login`). `make eval-researcher|eval-judge|eval-content` for one agent. `python3 scripts/run_evals.py --summarize results/<run>` re-summarizes a saved run.

## Rules

- Never copy or edit the agents. They load from `$AGENTS_DIR` (default `../multi-agent-loop/codelab-complete/agents`) through the shims in `agents/<name>/__init__.py`, because the codelab's `__init__.py` does not import `agent.py`. Do not modify the multi-agent-loop checkout; ADK's eval history goes to `results/<run>/adk/` via `--eval_storage_uri`.
- Every count and verdict is computed in code (`mal_evals/scorers.py`), never by a model. A model only judges rubrics. Add a scorer with a unit test, then wrap it in `mal_evals/adk_metrics.py` and name it under `custom_metrics` in the agent's `test_config.json`.
- `google_search` is model-side and leaves no `function_call`, so tool-trajectory metrics cannot see it; search use comes from grounding metadata.
- Read field names from the installed `google/adk/evaluation/*` before editing evalsets or configs; `make test` validates them.
- Keep each measured run's `results/<timestamp>/` committed as evidence, and record dated findings in `NOTES.md`.
- No virtualenvs, no `uv run`: use the active `python3` and `pip`. Keep packages at their latest; never downgrade. ruff stays clean.
- Commit straight to `main` and push.
