---
title: "Twenty Runs per Case: Evaluating the Agents of an ADK Research Loop With adk eval"
published: false
description: "Evalsets for the researcher, judge and content builder of Google's multi-agent codelab, run 20 times per case on google-adk 2.16.1, with every count computed in code and a 95% range on every pass rate."
tags: adk, gemini, python, ai
cover_image: https://raw.githubusercontent.com/xbill9/multi-agent-loop-evals/main/article/devto-cover.af0edfe9.jpg
---

This article provides a step by step guide to evaluating the three worker agents of Google's multi-agent codelab with `adk eval`. A researcher searches the web, a judge decides whether the research is good enough, and a content builder writes the course. Each agent gets an evalset, every count and verdict is computed in code, and every case runs 20 times.

https://github.com/xbill9/multi-agent-loop-evals

**Twenty runs per case show which test cases are steady and which sit on the line.** On google-adk 2.16.1 the researcher passed 80 of 80 runs, the content builder 80 of 80, and the judge gave the right verdict in 199 of 200. A pass-labelled set of coffee findings, judged pass in 15 of 20 runs, went to 20 of 20 once it covered the three topics the judge kept asking for.

---

#### What Is Being Evaluated?

The agents come from [multi-agent-loop](https://github.com/xbill9/multi-agent-loop), the ADK 2.0 version of Google's "Building a Multi-Agent System" codelab. All three run `gemini-3-flash-preview`.

| Agent | What it does | Checked in code | Checked by a model |
| :--- | :--- | :--- | :--- |
| Researcher | Answers a question with Google Search | Search queries in the grounding metadata | Specific facts, stays on topic |
| Judge | Returns `pass` or `fail` on research findings | Verdict equals the label | — |
| Content builder | Writes a course from approved findings | One `#` title, 3 or more `##` sections, no doubled heading markers | Uses the findings, every section has content, on topic |

The judge is the agent whose answer can be wrong in a way code can see, so its evalset carries labels: 5 sets of findings that should fail and 5 that should pass.

---

#### At This Point You Should Have…

- Python 3.11 or newer with pip
- A Gemini API key, or a Google Cloud project with Vertex AI and application default credentials
- `git` and `make`

---

#### Step 1 — Install, Clone and Check Offline

```bash
git clone https://github.com/xbill9/multi-agent-loop-evals
cd multi-agent-loop-evals
make install     # google-adk[eval] and a2a-sdk[http-server] into the active python3
make agents      # clones multi-agent-loop next to this repo
make check
```

```plaintext
ruff check .
All checks passed!
lint OK
python3 -m compileall -q mal_evals agents scripts tests
python3 scripts/validate_evalsets.py
ok    content_builder: 4 cases, metrics ['course_structure_ok', 'rubric_based_final_response_quality_v1']
ok    judge: 10 cases, metrics ['judge_verdict_match'], labels {'fail': 5, 'pass': 5}
ok    judge_coffee_ab: 2 cases, metrics ['judge_verdict_match'], labels {'pass': 2}
ok    researcher: 4 cases, metrics ['researcher_searched', 'rubric_based_final_response_quality_v1']
python3 -m unittest discover -s tests
...................
----------------------------------------------------------------------
Ran 19 tests in 0.017s

OK
test OK
```

`make check` calls no model. It parses every evalset and config with ADK's own `EvalSet` and `EvalConfig` classes, so a misspelt field fails here and never costs a live run.

---

#### Step 2 — Load the Real Agents Through a Two-Line Shim

`adk eval` imports an agent folder's `__init__.py` as the module `agent` and looks for `root_agent` on it. The codelab's `__init__.py` files set up the environment and leave `agent.py` unimported, so each folder under `agents/` here is a shim:

```python
"""Shim: `adk eval` runs the real judge from the multi-agent-loop checkout."""

from mal_evals import load_root_agent

root_agent = load_root_agent("judge")
```

`load_root_agent` imports `agent.py` from `$AGENTS_DIR` by path. The eval runs the codelab's file as it is, and the eval repo holds no copy of it. ADK's result files go to `results/<run>/adk/` through `--eval_storage_uri`, which keeps the codelab checkout clean; every run records `"agents_dirty": false`.

---

#### Step 3 — Label the Judge's Cases in the Evalset

Each case is one user message and the expected reply. For the judge, the expected reply is the verdict:

```json
{
  "eval_id": "fail_tokyo_one_line",
  "conversation": [{
    "user_content": {"role": "user", "parts": [{"text":
      "Create a course about Tokyo population in 2020.\n\nresearch_findings:\nTokyo is a city."}]},
    "final_response": {"role": "model", "parts": [{"text":
      "{\"status\": \"fail\", \"feedback\": \"\"}"}]}
  }]
}
```

The fail-labelled cases are vague, one line long or wrong. The pass-labelled cases are 7 to 11 dated, specific bullets with sources, on coffee, photosynthesis, the TCP handshake, the water cycle and Roman aqueducts.

---

#### Step 4 — Count in Code, Grade Rubrics With a Model

A metric that a few lines of Python can compute is a custom metric. The judge's is the whole check:

```python
def judge_verdict_match(eval_metric, actual_invocations, expected_invocations,
                        conversation_scenario=None) -> EvaluationResult:
    """1.0 when the judge's status equals the labeled status in the evalset."""
    scores = []
    for i, inv in enumerate(actual_invocations):
        want = parse_verdict(response_text(expected_invocations[i])) if expected_invocations else None
        got = parse_verdict(response_text(inv))
        scores.append(1.0 if want is not None and got == want else 0.0)
    return _result(actual_invocations, expected_invocations, scores)
```

`test_config.json` names it under `custom_metrics` and gives it a threshold under `criteria`:

```json
{
  "criteria": {"judge_verdict_match": 1.0},
  "custom_metrics": {
    "judge_verdict_match": {
      "code_config": {"name": "mal_evals.adk_metrics.judge_verdict_match"}
    }
  }
}
```

Quality that needs reading goes to ADK's `rubric_based_final_response_quality_v1`, with `gemini-2.5-flash` grading 3 samples against plain-language rubrics such as "Every ## section has explanatory bullets or paragraphs under it". The model grades the rubric; the counts, the verdict match and the pass rate all come from `mal_evals/scorers.py`, which has its own unit tests.

---

#### Step 5 — Read Google Search From the Grounding Metadata

The researcher's `google_search` is a tool Gemini runs on the model side, so no `function_call` event reaches ADK. ADK's `tool_call_count_v1` reads 0.0 on every researcher run, and a tool-trajectory metric expecting a `google_search` call cannot pass.

The search shows up in the grounding metadata ADK keeps on each event:

```python
def grounding_counts(grounding_metadatas: list[dict]) -> dict:
    queries = 0
    chunks = 0
    for gm in grounding_metadatas:
        if not gm:
            continue
        queries += len(gm.get("web_search_queries") or [])
        chunks += len(gm.get("grounding_chunks") or [])
    return {"search_queries": queries, "sources": chunks, "ok": queries > 0}
```

`researcher_searched` passes a run with at least one query in `web_search_queries`.

---

#### Step 6 — Run Every Case Twenty Times

`NUM_RUNS` passes through to ADK's `--num_runs`. Each run is its own session, and the summary is computed from ADK's result files:

```bash
make eval BACKEND=gemini NUM_RUNS=20
```

```plaintext
researcher: 80 of 80 case runs passed (100%, 95% CI 95% to 100%), 4 of 4 cases passed every run, 0 runs errored
    searched 80 of 80, 341 queries
judge: 199 of 200 case runs passed (100%, 95% CI 97% to 100%), 9 of 10 cases passed every run, 0 runs errored
    verdicts correct 199 of 200
    fail_coffee_vague              20 of 20 CI  84% to 100%  expected fail, got fail 20
    fail_french_revolution_thin    20 of 20 CI  84% to 100%  expected fail, got fail 20
    fail_kubernetes_vague          20 of 20 CI  84% to 100%  expected fail, got fail 20
    fail_photosynthesis_wrong      20 of 20 CI  84% to 100%  expected fail, got fail 20
    fail_tokyo_one_line            20 of 20 CI  84% to 100%  expected fail, got fail 20
    pass_coffee                    20 of 20 CI  84% to 100%  expected pass, got pass 20
    pass_photosynthesis            20 of 20 CI  84% to 100%  expected pass, got pass 20
    pass_roman_aqueducts           19 of 20 CI  76% to  99%  expected pass, got fail 1, pass 19
    pass_tcp_handshake             20 of 20 CI  84% to 100%  expected pass, got pass 20
    pass_water_cycle               20 of 20 CI  84% to 100%  expected pass, got pass 20
content_builder: 80 of 80 case runs passed (100%, 95% CI 95% to 100%), 4 of 4 cases passed every run, 0 runs errored
    structure ok 80 of 80, doubled markers 0
```

The judge rejected all 100 runs of the fail-labelled findings and passed 99 of 100 runs of the pass-labelled ones.

`run.json` beside each result records what was measured, written when the run starts:

```json
{
  "agents_commit": "4cb85af4838de3d2d67ef8bf88322f97852a6680",
  "agents_dirty": false,
  "models": {"content_builder": "gemini-3-flash-preview", "judge": "gemini-3-flash-preview", "researcher": "gemini-3-flash-preview"},
  "backend": "gemini",
  "versions": "google-adk==2.16.1, google-genai==3.9.0, opentelemetry-api==1.46.1"
}
```

---

#### Step 7 — Put a Range on Every Pass Rate

Each rate in the output carries a 95% Wilson score interval, the range of true pass rates that fits the observed count:

```python
def wilson_interval(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))
```

One pass in one run leaves the range at 20.7% to 100.0%. Twenty passes in twenty runs narrow it to 83.9% to 100.0%, and 199 of 200 to 97.2% to 99.9%. The unit test pins three reference values: 20 of 20, 0 of 20 and 10 of 20.

---

#### Step 8 — Find the Borderline Case

The coffee findings in `evals/judge_coffee_ab/` come in two versions, both labelled pass. `pass_coffee_original` has eight bullets: origins in Ethiopia and Yemen, coffee houses, the spread to Java, Martinique and Brazil, processing, instant coffee and espresso. `pass_coffee_complete` adds three bullets: colonial plantation labour and slavery, coffee leaf rust in Ceylon, and the "three waves" of 20th-century coffee.

```bash
make eval-coffee-ab BACKEND=gemini NUM_RUNS=20
```

```plaintext
judge_coffee_ab: 35 of 40 case runs passed (88%, 95% CI 74% to 95%), 1 of 2 cases passed every run, 0 runs errored
    verdicts correct 35 of 40
    pass_coffee_complete           20 of 20 CI  84% to 100%  expected pass, got pass 20
    pass_coffee_original           15 of 20 CI  53% to  89%  expected pass, got fail 5, pass 15
```

All 5 fail verdicts on the original asked for the "Three Waves" and for colonial labour, and 4 of them named slavery. Fisher's exact test on 20 of 20 against 15 of 20 gives p = 0.0471. The judge's instruction asks for findings "sufficient to create a high-quality course", and eight bullets on several centuries of world history meet that bar in some runs and miss it in others.

The judge evalset uses the complete version as `pass_coffee`, which passed 20 of 20 in Step 6. The original stays in `judge_coffee_ab` as a known borderline input.

---

#### Step 9 — Read the One Remaining Miss

`pass_roman_aqueducts` was judged fail in run 6 of 20:

```plaintext
"The research provides a strong technical and engineering foundation, but it lacks key historical and social context necessary for a comprehensive course. Specifically, the findings should include: 1) The social and economic impact of the aqueducts, such as their role in public health and urban growth. 2) Details on the labor force used for construction and maintenance (e.g., slaves, soldiers, and the 'familia aquarum'). 3) The eventual decline and maintenance challenges during the late empire and the Middle Ages. 4) Comparative data on the volume of water delivered to Rome versus other ancient cities to illustrate the scale of the achievement."
```

It is the same request the coffee case drew: social history and labour on top of an engineering account. At 19 of 20 the range is 76.4% to 99.1%, so one miss in twenty does not yet say whether this case sits on the line too. More runs of that one case would tell.

---

#### 🔎 Tip: google-adk 2.16.1 Needs a Patch for opentelemetry-api 1.46.1

With both at their latest release, ADK fails on import:

```plaintext
$ python3 -c "import google.adk.telemetry.tracing"
        schema_url=Schemas.V1_36_0.value,
    )
TypeError: get_logger() got an unexpected keyword argument 'instrumenting_module_name'
```

In opentelemetry-api 1.46.1, `get_logger` takes `name` where ADK passes `instrumenting_module_name`. `mal_evals/otel_compat.py` maps the old keywords to the new ones, and `scripts/adk.py` applies it before ADK's CLI loads:

```plaintext
$ python3 scripts/adk.py --version
adk, version 2.16.1
```

The patch checks the signature first and does nothing once ADK passes `name=`.

---

#### 🔎 Tip: Stamp Each Run With Its Versions When It Starts

A result is only comparable to another taken on the same packages. `run.json` writes `google-adk`, `google-genai` and `opentelemetry-api` as `name==version`, together with the codelab's commit and whether its checkout had changes, before the first case runs.

---

#### Compare and Contrast

| | One run per case | Twenty runs per case |
| :--- | :--- | :--- |
| 95% range after a single pass | 20.7% to 100.0% | 83.9% to 100.0% after 20 of 20 |
| Original coffee findings | pass or fail, depending on the run | 15 of 20, 53.1% to 88.8% |
| Judge model calls for the suite | 10 | 200 |
| Steady case or borderline case | cannot tell | visible in the per-case counts |

---

#### So, Which One?

Twenty runs per case for any judgement an agent makes. The judge suite's 200 runs are one model call each, and they show a borderline test case as 15 of 20, where any single run reports a plain pass or fail. One run per case is enough while writing an evalset, to check that the cases parse and the metrics score.

---

#### Summary

The goal of this article was to evaluate the researcher, judge and content builder of an ADK research loop with numbers that hold up from one run to the next. The key to the solution was computing every count in code, running every case 20 times, and reporting each pass rate with its 95% range. The results on google-adk 2.16.1 were:

- 🟢 Judge: 199 of 200 correct verdicts (97.2% to 99.9%); 100 of 100 on fail-labelled findings, 99 of 100 on pass-labelled ones
- 🟢 Researcher: 80 of 80 runs searched, 341 search queries, all read from grounding metadata
- 🟢 Content builder: 80 of 80 runs with one title, 3 or more sections and 0 doubled heading markers
- 🟢 Coffee findings with three more topics: judged pass in 20 of 20 runs against 15 of 20 for the original (Fisher's exact test, p = 0.0471)
- ⚠️ `pass_roman_aqueducts`: 19 of 20, with feedback asking for the same kind of social history
- ⚠️ The rubric metric scored 1.0 on all 160 researcher and content builder runs, and neither evalset has a case built to fail, so those two suites show the agents meet the checks without showing the rubric marks a bad answer down
- ❌ google-adk 2.16.1 with opentelemetry-api 1.46.1 fails on import without `mal_evals/otel_compat.py`

The runs used one workstation (Python 3.14.7), the Gemini API, `gemini-3-flash-preview` for all three agents and `gemini-2.5-flash` for the rubric grading, with the codelab at commit `4cb85af`. Each suite ran once with 20 runs per case. The test findings were written for these evalsets and were not fact-checked against their listed sources; they test the judge on detailed findings against vague or wrong ones, and leave factual accuracy out.

The strategy for evaluating a multi-agent ADK research loop was validated with an incremental step by step approach.

---

#### References

- Evals repository: https://github.com/xbill9/multi-agent-loop-evals
- Agents under test: https://github.com/xbill9/multi-agent-loop
- Agent Development Kit: https://github.com/google/adk-python
- ADK evaluation docs: https://google.github.io/adk-docs/evaluate/
- Wilson score interval: https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval#Wilson_score_interval
