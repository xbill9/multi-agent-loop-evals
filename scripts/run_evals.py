#!/usr/bin/env python3
"""Run the ADK evalsets for the researcher, judge and content builder.

Each agent runs through `adk eval` with its evalset and test_config.json, and
ADK's raw result files are kept under results/<timestamp>/adk/. The summary is
then computed here, in code, from those files: pass counts per agent, the
judge's verdict accuracy with every miss listed, the course structure counts
and the researcher's search counts.

usage: run_evals.py [AGENT ...] [--out DIR] [--summarize DIR]
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from mal_evals.scorers import course_structure  # noqa: E402
from mal_evals.scorers import grounding_counts  # noqa: E402
from mal_evals.scorers import parse_verdict  # noqa: E402

AGENTS = ["researcher", "judge", "content_builder"]
PASSED = 1  # EvalStatus.PASSED in ADK's result files
# Reported by ADK on every case; informational, not pass/fail.
EFFICIENCY = {"tool_call_count_v1", "inference_call_count_v1", "token_usage_v1", "invocation_duration_v1"}


def text_of(content: dict | None) -> str:
    parts = (content or {}).get("parts") or []
    return "".join(p.get("text") or "" for p in parts if not p.get("thought"))


def latest_result(out: Path, agent: str) -> dict:
    history = out / "adk" / agent / ".adk" / "eval_history"
    files = sorted(history.glob("*.evalset_result.json"), key=os.path.getmtime)
    if not files:
        raise FileNotFoundError(f"no ADK result for {agent} under {history}")
    data = json.loads(files[-1].read_text())
    return json.loads(data) if isinstance(data, str) else data


def labels(agent: str) -> dict[str, str]:
    evalset = json.loads((REPO / "evals" / agent / f"{agent}.evalset.json").read_text())
    out = {}
    for case in evalset["eval_cases"]:
        final = case["conversation"][0].get("final_response")
        out[case["eval_id"]] = parse_verdict(text_of(final))
    return out


def summarize_agent(out: Path, agent: str) -> dict:
    result = latest_result(out, agent)
    cases = []
    for case in sorted(result["eval_case_results"], key=lambda c: c["eval_id"]):
        metrics = {m["metric_name"]: m.get("score") for m in case["overall_eval_metric_results"]}
        per_invocation = case["eval_metric_result_per_invocation"]
        # A case whose inference crashed has no invocation; it counts as failed.
        inv = per_invocation[0]["actual_invocation"] if per_invocation else {}
        reply = text_of(inv.get("final_response"))
        row = {
            "eval_id": case["eval_id"],
            "passed": case["final_eval_status"] == PASSED,
            "metrics": metrics,
            "reply_chars": len(reply),
        }
        if not per_invocation:
            row["error"] = "no invocation recorded: inference failed, see the agent's log"
        if agent == "judge":
            row["verdict"] = parse_verdict(reply)
        if agent == "content_builder":
            row["structure"] = course_structure(reply)
        if agent == "researcher":
            events = (inv.get("intermediate_data") or {}).get("invocation_events") or []
            row["grounding"] = grounding_counts([e.get("grounding_metadata") for e in events])
        cases.append(row)

    summary = {
        "agent": agent,
        "eval_set_result_id": result["eval_set_result_id"],
        "cases": len(cases),
        "passed": sum(c["passed"] for c in cases),
        "case_results": cases,
    }
    if agent == "judge":
        want = labels(agent)
        misses = [
            {"eval_id": c["eval_id"], "expected": want[c["eval_id"]], "got": c["verdict"]}
            for c in cases
            if c["verdict"] != want[c["eval_id"]]
        ]
        summary["verdicts_correct"] = len(cases) - len(misses)
        summary["misses"] = misses
    if agent == "content_builder":
        summary["structure_ok"] = sum(c["structure"]["ok"] for c in cases)
        summary["doubled_markers"] = sum(c["structure"]["doubled"] for c in cases)
    if agent == "researcher":
        summary["searched"] = sum(c["grounding"]["ok"] for c in cases)
        summary["search_queries"] = sum(c["grounding"]["search_queries"] for c in cases)
    return summary


def run_agent(out: Path, agent: str) -> int:
    log = out / f"{agent}.log"
    cmd = [
        "adk", "eval", f"agents/{agent}", f"evals/{agent}/{agent}.evalset.json",
        "--eval_storage_uri", f"file://{out / 'adk'}",
    ]
    pythonpath = os.pathsep.join(filter(None, [str(REPO), os.environ.get("PYTHONPATH")]))
    env = {**os.environ, "PYTHONPATH": pythonpath}
    print(f"running {agent} ...", flush=True)
    started = time.monotonic()
    with log.open("w") as f:
        code = subprocess.call(cmd, cwd=REPO, env=env, stdout=f, stderr=subprocess.STDOUT)
    print(f"  {agent}: exit {code}, {time.monotonic() - started:.0f} s, log {log.relative_to(REPO)}")
    return code


def print_table(summaries: list[dict]) -> None:
    print()
    print(f"{'agent':<16}{'cases passed':<14}detail")
    for s in summaries:
        if s["agent"] == "judge":
            detail = f"{s['verdicts_correct']} of {s['cases']} verdicts correct"
        elif s["agent"] == "content_builder":
            detail = (
                f"structure ok {s['structure_ok']} of {s['cases']}, doubled markers {s['doubled_markers']}"
            )
        else:
            detail = f"searched {s['searched']} of {s['cases']}, {s['search_queries']} queries"
        print(f"{s['agent']:<16}{str(s['passed']) + ' of ' + str(s['cases']):<14}{detail}")
        for c in s["case_results"]:
            scores = ", ".join(
                f"{k}={v:g}" for k, v in c["metrics"].items() if v is not None and k not in EFFICIENCY
            )
            print(f"    {'PASS' if c['passed'] else 'FAIL'} {c['eval_id']}: {scores or c.get('error', '')}")
        for m in s.get("misses", []):
            print(f"    miss: {m['eval_id']} expected {m['expected']}, got {m['got']}")


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("agents", nargs="*", default=AGENTS, choices=AGENTS)
    ap.add_argument("--out", type=Path, help="results directory (default results/<UTC timestamp>)")
    ap.add_argument("--summarize", type=Path, help="only summarize an existing results directory")
    args = ap.parse_args()

    if args.summarize:
        out = args.summarize.resolve()
        agents = [a for a in args.agents if (out / "adk" / a).exists()]
    else:
        out = (args.out or REPO / "results" / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())).resolve()
        out.mkdir(parents=True, exist_ok=True)
        agents = args.agents
        for agent in agents:
            run_agent(out, agent)

    summaries = []
    for agent in agents:
        try:
            summaries.append(summarize_agent(out, agent))
        except FileNotFoundError as e:
            print(f"  {agent}: {e}")
    (out / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    print_table(summaries)
    print(f"\nsummary: {(out / 'summary.json').relative_to(REPO) if out.is_relative_to(REPO) else out}")
    return 0 if summaries and all(s["passed"] == s["cases"] for s in summaries) else 1


if __name__ == "__main__":
    sys.exit(main())
