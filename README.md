# multi-agent-loop-evals

ADK evalsets for the three remote agents of [multi-agent-loop](https://github.com/xbill9/multi-agent-loop): the researcher, the judge, and the content builder. The evals run the real agent code from a sibling checkout; nothing is copied.

| Agent | Evalset | Metrics |
| --- | --- | --- |
| researcher | 4 research requests | `researcher_searched` (Google Search grounding, in code), `rubric_based_final_response_quality_v1` (specific facts, on topic) |
| judge | 10 labeled findings: 5 fail, 5 pass | `judge_verdict_match` (parses the judge's JSON, compares with the label, in code) |
| content_builder | 4 sets of approved findings | `course_structure_ok` (one `#` title, at least 3 `##` sections, no `## ##`, in code), `rubric_based_final_response_quality_v1` |

Measured results are in [NOTES.md](NOTES.md).

## Run it

```bash
git clone https://github.com/xbill9/multi-agent-loop-evals.git
cd multi-agent-loop-evals
make agents     # clones multi-agent-loop next to this repo if it is not there
make install    # google-adk[eval], a2a-sdk[http-server]
make check      # offline
make eval       # live: calls Gemini
```

`make eval` uses Vertex AI with application default credentials and the project from `gcloud config`. To use the Gemini API instead: `make eval BACKEND=gemini` (key read from `~/gemini.key`, or set `GEMINI_KEY_FILE`).

One agent at a time: `make eval-researcher`, `make eval-judge`, `make eval-content`.

Repeated runs: `make eval NUM_RUNS=20` runs every case 20 times (ADK `--num_runs`) and reports each case as k of 20 passed with a 95% Wilson interval. One run per case cannot tell a steady result from a lucky one.

Each run writes `results/<UTC timestamp>/`: ADK's raw result files under `adk/`, one `adk eval` log per agent, `run.json` (agents commit, models, ADK version, backend, runs per case) and `summary.json`, whose counts are computed by `scripts/run_evals.py`. `make eval` exits non-zero when any case fails.

## Cloud Shell

```bash
gcloud config set project YOUR_PROJECT_ID
gcloud services enable aiplatform.googleapis.com
git clone https://github.com/xbill9/multi-agent-loop-evals.git
cd multi-agent-loop-evals
make agents install check eval
```

Cloud Shell supplies credentials from its metadata server, so the default Vertex AI backend needs no login. (Untested on Cloud Shell so far.)

## Layout

- `evals/<agent>/<agent>.evalset.json` and `test_config.json`: ADK evalsets and criteria.
- `agents/<agent>/__init__.py`: shims that load `$AGENTS_DIR/<agent>/agent.py` for `adk eval`.
- `mal_evals/scorers.py`: code-side scorers (pure functions); `mal_evals/adk_metrics.py`: the ADK custom metrics that call them.
- `scripts/run_evals.py`: runs `adk eval` per agent and summarizes; `scripts/validate_evalsets.py`: offline schema check.
- `tests/`: unit tests for the scorers and metrics.
