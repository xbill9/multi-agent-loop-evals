# Notes

Measured results, newest first.

## 2026-12-04: second run, `make eval BACKEND=gemini`

Results in `results/20261204T191902Z/`, 60 s: researcher 4 of 4, judge 9 of 10, content builder 4 of 4. The judge's miss is `pass_coffee` again, labeled pass and judged fail: across 3 runs of that case, fail 2 times and pass once.

## 2026-12-02: first run of the three evalsets

Setup: google-adk 2.15.0 (`google-adk[eval]`), a2a-sdk 1.3.1, Python 3.14.7, agents from `xbill9/multi-agent-loop` `codelab-complete/agents` at its `main` (model `gemini-3-flash-preview` as each `agent.py` hardcodes). Rubric judge `gemini-2.5-flash`, 3 samples.

### `make check`

`ruff` clean; `validate_evalsets.py`: content_builder 4 cases, judge 10 cases (5 labeled fail, 5 labeled pass), researcher 4 cases, all parse as ADK `EvalSet`/`EvalConfig`; 15 unit tests OK.

### `make eval BACKEND=gemini`

Results in `results/20261202T225322Z/` (ADK's raw `evalset_result.json` files, `adk eval` logs, `summary.json`).

| Agent | Cases passed | Code-side detail | Wall time |
| --- | --- | --- | --- |
| researcher | 4 of 4 | searched in 4 of 4; 18 search queries (2 to 9 per case) | 25 s |
| judge | 9 of 10 | 9 of 10 verdicts correct; 5 of 5 fails caught | 17 s |
| content_builder | 4 of 4 | structure ok 4 of 4 (one `#` title, 5 to 7 `##` sections), 0 doubled heading markers | 19 s |

The rubric metric scored 1.0 on all 4 researcher and all 4 content builder cases.

The judge's one miss: `pass_coffee`, labeled pass, judged fail. Its feedback asked for colonial-era enslaved labour on plantations, the "three waves" of coffee, and the "penny universities". The same case judged pass in an earlier single-case run the same day, so the judge's verdict on that case varies from run to run: 1 pass and 1 fail in 2 runs. Repeat runs (`--num_runs`) would put a rate on it.

### `make eval` on Vertex AI (the default backend) fails on this workstation

Every case fails at inference, before any metric runs:

```
google.auth.exceptions.RefreshError: Reauthentication is needed. Please run `gcloud auth application-default login` to reauthenticate.
```

In the summary those cases show as `no invocation recorded`. The application default credentials need an interactive login, so the run above used `BACKEND=gemini` (Gemini API key from `~/gemini.key`) instead.

### `google_search` is invisible to tool-trajectory metrics

The researcher's `google_search` is a model-side tool: Gemini runs the search, so no `function_call` reaches ADK's events. ADK's own `tool_call_count_v1` is 0 on every researcher case, so `tool_trajectory_avg_score` with an expected `google_search` call cannot pass. Search use is read from the grounding metadata instead, which ADK keeps on each `InvocationEvent`: `researcher_searched` passes when there is at least one `web_search_queries` entry.

### `adk eval` cannot load the codelab's agent folders directly

`adk eval` imports `<agent folder>/__init__.py` as the module `agent` and looks for `root_agent` on it. The codelab's `__init__.py` files only set up the environment and never import `agent.py`, so each folder under `agents/` here is a shim that loads the real `agent.py` from `AGENTS_DIR`. This also keeps ADK's eval history out of the multi-agent-loop checkout (`--eval_storage_uri file://results/<run>/adk`).

### Fixture caveat

The judge's "pass" findings and the content builder's input findings are fixtures written for this eval. They were not fact-checked against their listed sources; they test the judge on detailed, specific findings against vague or wrong ones, not on factual accuracy.
