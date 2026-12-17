#!/usr/bin/env python3
"""Run the ADK evalsets for the researcher, judge and content builder.

Each agent runs through `adk eval` with its evalset and test_config.json, and
ADK's raw result files are kept under results/<timestamp>/adk/. The summary is
then computed here, in code, from those files: pass counts per agent, the
judge's verdict accuracy with every miss listed, the course structure counts
and the researcher's search counts.

With --num-runs N every case runs N times (ADK's --num_runs) and each case is
reported as k of N runs passed with a 95% Wilson interval, all computed here.
The agents' git commit, model names, ADK version and backend are recorded in
run.json so a run can be tied to exactly what it measured.

usage: run_evals.py [AGENT ...] [--num-runs N] [--out DIR] [--summarize DIR]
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
from mal_evals.scorers import wilson_interval  # noqa: E402

AGENTS = ["researcher", "judge", "content_builder"]
# Extra suites: evals/<suite>/ run against an agent other than its own name.
# judge_coffee_ab: the original pass_coffee findings beside the version with the
# three topics the judge asked for, to measure the effect of those topics alone.
# judge_shallow: research the Nova 2 Lite researcher wrote in strands-multi-agent-loop-bedrock-evals,
# labeled with the verdict Claude Sonnet 4.6 would have given.
# judge_shallow_loop: the same research in the Strands loop's wording.
SUITES = {
    **{a: a for a in AGENTS},
    "judge_coffee_ab": "judge",
    "judge_shallow": "judge",
    "judge_shallow_loop": "judge",
}
PASSED = 1  # EvalStatus.PASSED in ADK's result files
# Reported by ADK on every case; informational, not pass/fail.
EFFICIENCY = {"tool_call_count_v1", "inference_call_count_v1", "token_usage_v1", "invocation_duration_v1"}


def text_of(content: dict | None) -> str:
    parts = (content or {}).get("parts") or []
    return "".join(p.get("text") or "" for p in parts if not p.get("thought"))


def storage(out: Path, suite: str) -> Path:
    """ADK writes under <storage>/<agent folder>/.adk; extra suites get their own."""
    return out / "adk" if suite == SUITES[suite] else out / "adk" / suite


def latest_result(out: Path, suite: str) -> dict:
    agent = SUITES[suite]
    history = storage(out, suite) / agent / ".adk" / "eval_history"
    files = sorted(history.glob("*.evalset_result.json"), key=os.path.getmtime)
    if not files:
        raise FileNotFoundError(f"no ADK result for {agent} under {history}")
    data = json.loads(files[-1].read_text())
    return json.loads(data) if isinstance(data, str) else data


def labels(suite: str) -> dict[str, str]:
    evalset = json.loads((REPO / "evals" / suite / f"{suite}.evalset.json").read_text())
    out = {}
    for case in evalset["eval_cases"]:
        final = case["conversation"][0].get("final_response")
        out[case["eval_id"]] = parse_verdict(text_of(final))
    return out


def summarize_agent(out: Path, suite: str) -> dict:
    agent = SUITES[suite]
    result = latest_result(out, suite)
    cases = []
    ordered = sorted(
        result["eval_case_results"], key=lambda c: (c["eval_id"], c.get("repetition_index") or 0)
    )
    for case in ordered:
        metrics = {m["metric_name"]: m.get("score") for m in case["overall_eval_metric_results"]}
        per_invocation = case["eval_metric_result_per_invocation"]
        # A case whose inference crashed has no invocation; it counts as failed.
        inv = per_invocation[0]["actual_invocation"] if per_invocation else {}
        reply = text_of(inv.get("final_response"))
        row = {
            "eval_id": case["eval_id"],
            "run": case.get("repetition_index") or 0,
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

    want = labels(suite) if agent == "judge" else {}
    per_case = {}
    for c in cases:
        p = per_case.setdefault(c["eval_id"], {"eval_id": c["eval_id"], "runs": 0, "passed": 0, "errors": 0})
        p["runs"] += 1
        p["passed"] += c["passed"]
        p["errors"] += "error" in c
        if agent == "judge":
            p["expected"] = want[c["eval_id"]]
            key = c["verdict"] or "unparsable"
            p.setdefault("verdicts", {})
            p["verdicts"][key] = p["verdicts"].get(key, 0) + 1
    for p in per_case.values():
        lo, hi = wilson_interval(p["passed"], p["runs"])
        p["pass_rate"] = p["passed"] / p["runs"]
        p["wilson95"] = [round(lo, 4), round(hi, 4)]

    runs_total = len(cases)
    runs_passed = sum(c["passed"] for c in cases)
    lo, hi = wilson_interval(runs_passed, runs_total)
    summary = {
        "agent": suite,
        "eval_set_result_id": result["eval_set_result_id"],
        "cases": len(per_case),
        "runs_per_case": sorted({p["runs"] for p in per_case.values()}),
        "case_runs": runs_total,
        "case_runs_passed": runs_passed,
        "case_runs_errored": sum("error" in c for c in cases),
        "pass_rate": runs_passed / runs_total if runs_total else None,
        "wilson95": [round(lo, 4), round(hi, 4)],
        "cases_passed_every_run": sum(p["passed"] == p["runs"] for p in per_case.values()),
        "per_case": list(per_case.values()),
        "case_results": cases,
    }
    if agent == "judge":
        misses = [
            {"eval_id": c["eval_id"], "run": c["run"], "expected": want[c["eval_id"]], "got": c["verdict"]}
            for c in cases
            if c["verdict"] != want[c["eval_id"]]
        ]
        summary["verdicts_correct"] = runs_total - len(misses)
        summary["misses"] = misses
    if agent == "content_builder":
        summary["structure_ok"] = sum(c["structure"]["ok"] for c in cases)
        summary["doubled_markers"] = sum(c["structure"]["doubled"] for c in cases)
    if agent == "researcher":
        summary["searched"] = sum(c["grounding"]["ok"] for c in cases)
        summary["search_queries"] = sum(c["grounding"]["search_queries"] for c in cases)
    return summary


def run_agent(out: Path, suite: str, num_runs: int) -> int:
    agent = SUITES[suite]
    log = out / f"{suite}.log"
    cmd = [
        sys.executable, str(REPO / "scripts" / "adk.py"),
        "eval", f"agents/{agent}", f"evals/{suite}/{suite}.evalset.json",
        "--eval_storage_uri", f"file://{storage(out, suite)}",
        "--num_runs", str(num_runs),
    ]
    pythonpath = os.pathsep.join(filter(None, [str(REPO), os.environ.get("PYTHONPATH")]))
    env = {**os.environ, "PYTHONPATH": pythonpath}
    print(f"running {suite} ...", flush=True)
    started = time.monotonic()
    with log.open("w") as f:
        code = subprocess.call(cmd, cwd=REPO, env=env, stdout=f, stderr=subprocess.STDOUT)
    print(f"  {suite}: exit {code}, {time.monotonic() - started:.0f} s, log {log.relative_to(REPO)}")
    return code


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def print_table(summaries: list[dict]) -> None:
    print()
    for s in summaries:
        n = s["case_runs"]
        lo, hi = s["wilson95"]
        print(
            f"{s['agent']}: {s['case_runs_passed']} of {n} case runs passed "
            f"({pct(s['pass_rate'])}, 95% CI {pct(lo)} to {pct(hi)}), "
            f"{s['cases_passed_every_run']} of {s['cases']} cases passed every run, "
            f"{s['case_runs_errored']} runs errored"
        )
        if SUITES[s["agent"]] == "judge":
            print(f"    verdicts correct {s['verdicts_correct']} of {n}")
        elif SUITES[s["agent"]] == "content_builder":
            print(f"    structure ok {s['structure_ok']} of {n}, doubled markers {s['doubled_markers']}")
        else:
            print(f"    searched {s['searched']} of {n}, {s['search_queries']} queries")
        for p in s["per_case"]:
            lo, hi = p["wilson95"]
            extra = ""
            if "verdicts" in p:
                extra = f"  expected {p['expected']}, got " + ", ".join(
                    f"{k} {v}" for k, v in sorted(p["verdicts"].items())
                )
            print(
                f"    {p['eval_id']:<30}{p['passed']:>3} of {p['runs']:<3}"
                f"CI {pct(lo):>4} to {pct(hi):>4}{extra}"
            )


PACKAGES = ["google-adk", "google-genai", "opentelemetry-api"]


def provenance(agents: list[str], num_runs: int) -> dict:
    """What a run measured: agent commit, models, ADK version, backend."""
    agents_dir = Path(os.environ.get("AGENTS_DIR", REPO.parent / "multi-agent-loop/codelab-complete/agents"))

    def git(*a: str) -> str:
        r = subprocess.run(["git", "-C", str(agents_dir), *a], capture_output=True, text=True)
        return r.stdout.strip()

    models = {}
    for agent in sorted({SUITES[a] for a in agents}):
        src = (agents_dir / agent / "agent.py").read_text()
        found = [line.split("=", 1)[1].strip().strip("\"'") for line in src.splitlines()
                 if line.startswith("MODEL =")]
        models[agent] = found[0] if found else None
    from importlib.metadata import version

    return {
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "num_runs": num_runs,
        "agents": agents,
        "agents_dir": str(agents_dir),
        "agents_commit": git("rev-parse", "HEAD"),
        "agents_dirty": bool(git("status", "--porcelain", "--", ".")),
        "models": models,
        "backend": "vertex" if os.environ.get("GOOGLE_GENAI_USE_VERTEXAI", "").lower() == "true"
        else "gemini",
        "google_adk": version("google-adk"),
        # One line in name==version form, written when the run starts.
        "versions": ", ".join(f"{p}=={version(p)}" for p in PACKAGES),
        "python": sys.version.split()[0],
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("agents", nargs="*", default=AGENTS, choices=list(SUITES))
    ap.add_argument("--num-runs", type=int, default=1, help="runs per case (ADK --num_runs)")
    ap.add_argument("--out", type=Path, help="results directory (default results/<UTC timestamp>)")
    ap.add_argument("--summarize", type=Path, help="only summarize an existing results directory")
    args = ap.parse_args()

    if args.summarize:
        out = args.summarize.resolve()
        agents = [a for a in args.agents if (storage(out, a) / SUITES[a]).exists()]
    else:
        out = (args.out or REPO / "results" / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())).resolve()
        out.mkdir(parents=True, exist_ok=True)
        agents = args.agents
        (out / "run.json").write_text(json.dumps(provenance(agents, args.num_runs), indent=2) + "\n")
        for agent in agents:
            run_agent(out, agent, args.num_runs)

    summaries = []
    for agent in agents:
        try:
            summaries.append(summarize_agent(out, agent))
        except FileNotFoundError as e:
            print(f"  {agent}: {e}")
    (out / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    print_table(summaries)
    print(f"\nsummary: {(out / 'summary.json').relative_to(REPO) if out.is_relative_to(REPO) else out}")
    return 0 if summaries and all(s["case_runs_passed"] == s["case_runs"] for s in summaries) else 1


if __name__ == "__main__":
    sys.exit(main())
