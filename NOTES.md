# Notes

Measured results, newest first.

## 2026-12-16: the judge on the Strands loop's own research, two wordings, 20 runs per case

Two new judge suites built in [strands-multi-agent-loop-bedrock-evals](https://github.com/xbill9/strands-multi-agent-loop-bedrock-evals) (`eval/make_shallow_fixtures.py`): the 20 round-1 research texts the Nova 2 Lite researcher wrote in its two Strands Evals experiments, every one passed by the in-loop Nova judge, each labeled with the verdict Claude Sonnet 4.6 gave as a strict editor (15 pass, 5 fail; reasons in `evals/judge_shallow/judge_shallow.sources.json`). `judge_shallow` sends them in this suite's wording (`Create a course about X.` / `research_findings:`); `judge_shallow_loop` sends the same texts as the Strands graph does (`Original Task: X`, `Inputs from previous nodes:`, `From researcher:`, `  - Agent: <research>`, four text parts).

Setup from each `run.json`: agents at `multi-agent-loop` `4cb85af`, clean, `gemini-3-flash-preview`, google-adk 2.16.1, Gemini API, 20 runs per case, 0 errored. `make eval-shallow` and `make eval-shallow-loop` exit 1 because cases miss their labels.

| Times judged pass | `judge_shallow` (`results/20261217T011748Z/`) | `judge_shallow_loop` (`results/20261217T013032Z/`) |
| --- | --- | --- |
| Sonnet: pass, 15 texts | 42 of 300 | 59 of 300 |
| Sonnet: fail, 5 texts | 6 of 100 | 6 of 100 |
| Texts failed by majority | 18 of 20 | 17 of 20 |

The Gemini judge fails most of this research in either wording; the texts it passes most are the four longest, on the history of the bicycle. The Nova judge on the same texts passed 255 of 400 calls in this suite's wording and 392 of 400 in the loop's (counts and per-case table in that repo's `docs/evidence/judge-shallow-summary.txt`). The labels are one model's opinion; none of the texts were fact-checked here.

## 2026-12-13: all three agents and the coffee comparison on google-adk 2.16.1, 20 runs per case

Setup from each `run.json`: agents at `multi-agent-loop` `4cb85af`, clean, `gemini-3-flash-preview`; `google-adk==2.16.1, google-genai==3.9.0, opentelemetry-api==1.46.1` (stamped when each run started); Gemini API. 0 runs errored.

`results/20261214T014624Z/` (`make eval BACKEND=gemini NUM_RUNS=20`):

| Agent | Case runs passed | 95% CI | Cases passed every run |
| --- | --- | --- | --- |
| researcher | 80 of 80 | 95% to 100% | 4 of 4 |
| judge | 199 of 200 | 97% to 100% | 9 of 10 |
| content_builder | 80 of 80 | 95% to 100% | 4 of 4 |

Judge by label: fail-labeled 100 of 100, pass-labeled 99 of 100 (95% to 100%). `pass_coffee` (the replaced fixture) 20 of 20. The one miss is `pass_roman_aqueducts` in run 6 of 20, 19 of 20 (76% to 99%): its feedback asked for social and economic impact, the labour force, the decline after the empire, and water volumes. Researcher: searched in 80 of 80, 341 queries. Content builder: structure ok 80 of 80, 0 doubled markers. The rubric metric scored 1.0 on all 160 researcher and content builder runs.

`results/20261214T015728Z/` (`make eval-coffee-ab BACKEND=gemini NUM_RUNS=20`, new suite `evals/judge_coffee_ab`):

| Coffee findings | Judged pass | 95% CI |
| --- | --- | --- |
| `pass_coffee_original` | 15 of 20 | 53% to 89% |
| `pass_coffee_complete` (now `pass_coffee` in `evals/judge`) | 20 of 20 | 84% to 100% |

Fisher's exact test, two-sided: p = 0.047. On google-adk 2.15.0 the same comparison gave 11 of 20 and 20 of 20 (`results/20261204T225900Z-coffee-ab/`).

## 2026-12-13: `pass_coffee` fixture replaced, judge 200 of 200

`evals/judge/judge.evalset.json`: `pass_coffee` now carries the three extra bullets from `pass_coffee_complete` (plantation slavery, coffee leaf rust in Ceylon, the "three waves"). The original was a borderline case, judged pass in 28 of 40 runs, so a miss on it said more about the fixture than the judge.

Results in `results/20261214T014021Z/`: `make eval-judge BACKEND=gemini NUM_RUNS=20`. Agents at `multi-agent-loop` `4cb85af`, clean; `codelab-complete/agents` has no changes since `4f7cc2c`, the commit measured on 2026-12-04. google-adk 2.16.1, Gemini API, 200 distinct sessions, 0 errored, 125 s.

| Cases | Correct verdicts | 95% CI |
| --- | --- | --- |
| fail-labeled (5) | 100 of 100 | 96% to 100% |
| pass-labeled (5) | 100 of 100 | 96% to 100% |
| all 10 | 200 of 200 | 98% to 100% |

Every case gave the right verdict in 20 of 20 runs.

google-adk 2.16.1 with opentelemetry-api 1.46.1 (both the latest release) fails at import: `TypeError: get_logger() got an unexpected keyword argument 'instrumenting_module_name'`. `mal_evals/otel_compat.py` maps the old keyword names onto the new ones, and `run_evals.py` runs ADK through `scripts/adk.py`, which applies it first.

## 2026-12-04: why `pass_coffee` is the judge's one unstable case

Results in `results/20261204T225900Z-coffee-ab/` (`summary.json`, the evalset used, the log). Same setup as the 20-run entry below. Two cases, 20 runs each, interleaved in one `adk eval`: the original `pass_coffee` fixture, and `pass_coffee_complete`, the same text plus three bullets covering the gaps the judge named when it failed the original: colonial plantation slavery (Brazil abolished slavery in 1888), coffee leaf rust in Ceylon from the 1870s, and the "three waves" of 20th-century coffee.

| Fixture | Judged pass | 95% CI |
| --- | --- | --- |
| `pass_coffee` (original) | 11 of 20 | 34% to 74% |
| `pass_coffee_complete` | 20 of 20 | 84% to 100% |

Fisher's exact test, two-sided: p = 0.0012. With the gaps filled, the judge passes the coffee findings every time.

The original fixture passed 17 of 20 in `20261204T223620Z` and 11 of 20 here (p = 0.082, so the two runs do not differ at the 0.05 level). Pooled: 28 of 40, 55% to 82%. The original `pass_coffee` is a borderline fixture: eight bullets on a 500-year global topic leave out material a coffee history course usually covers, and the judge's instruction ("a strict editor", "sufficient to create a high-quality course") lets it fail them. The other four pass fixtures cover narrower topics and passed 20 of 20 each.

The extra bullets were written for this test and, like the other fixtures, were not fact-checked against sources. The committed evalset still uses the original fixture.

## 2026-12-04: 20 runs per case, `make eval BACKEND=gemini NUM_RUNS=20`

Results in `results/20261204T223620Z/` (`run.json`, `summary.json`, ADK result files, logs). Setup from `run.json`: agents at `multi-agent-loop` `4f7cc2c`, clean checkout, all three on `gemini-3-flash-preview`, google-adk 2.15.0, Gemini API. Every case ran 20 times, each in its own session (repetition indexes 0 to 19, 360 distinct sessions), 0 errored. 12 min 45 s wall time.

| Agent | Case runs passed | 95% CI | Cases passed every run |
| --- | --- | --- | --- |
| researcher | 80 of 80 | 95% to 100% | 4 of 4 |
| judge | 197 of 200 | 96% to 99% | 9 of 10 |
| content_builder | 80 of 80 | 95% to 100% | 4 of 4 |

Judge by label: fail-labeled cases 100 of 100 judged fail (96% to 100%); pass-labeled cases 97 of 100 judged pass (92% to 99%). All 3 misses are `pass_coffee`: 17 of 20 pass (64% to 95%). In each of the 3 failing runs the feedback asks for the same things: slavery and colonial labour on plantations, the "three waves of coffee", and in one run the coffee rust epidemic. The other 9 cases gave the same verdict in 20 of 20 runs.

The three earlier single runs of `pass_coffee` that have results directories (`20261202T225322Z` fail, `20261204T191902Z` fail, `20261204T214403Z` pass) are consistent with this rate: at a 3-in-20 fail rate, 2 or more fails in 3 runs has probability 0.061. Pooled, the case passed 18 of 23 evidenced runs (58% to 90%).

Researcher: searched in 80 of 80 runs, 329 search queries in total. Content builder: structure ok 80 of 80, 0 doubled heading markers.

Limit of these numbers: the rubric metric (`gemini-2.5-flash`, 3 samples) scored 1.0 on all 160 researcher and content builder runs, and neither evalset has a case built to fail. So 80 of 80 shows those agents meet the checks, but it does not show the rubric would mark a bad answer down. The judge evalset has 5 fail-labeled cases, and its numbers do show it separating good findings from bad.

Correction to the 2026-12-02 entry: the "earlier single-case run the same day" that judged `pass_coffee` pass has no results directory, so it is left out of the counts above.

## 2026-12-04: judge only, `make eval-judge BACKEND=gemini`

Results in `results/20261204T214403Z/`: 10 of 10, `pass_coffee` judged pass. One run per case; see the 20-run entry above for rates.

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
