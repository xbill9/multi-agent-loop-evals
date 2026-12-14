#!/usr/bin/env python3
"""Offline check of every evalset and test_config.json against ADK's own models.

For each agent: the evalset parses as an ADK EvalSet, the config as an
EvalConfig, every custom metric's function imports, the eval_ids are unique,
and every judge case carries a parsable pass/fail label.
"""

import importlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from google.adk.evaluation.eval_config import EvalConfig  # noqa: E402
from google.adk.evaluation.eval_set import EvalSet  # noqa: E402
from run_evals import SUITES  # noqa: E402

from mal_evals.scorers import parse_verdict  # noqa: E402

failed = 0
for agent_dir in sorted((REPO / "evals").iterdir()):
    agent = agent_dir.name
    evalset = EvalSet.model_validate_json((agent_dir / f"{agent}.evalset.json").read_text())
    config = EvalConfig.model_validate(json.loads((agent_dir / "test_config.json").read_text()))
    problems = []
    ids = [c.eval_id for c in evalset.eval_cases]
    if len(ids) != len(set(ids)):
        problems.append("duplicate eval_id")
    for name, custom in (config.custom_metrics or {}).items():
        module, func = custom.code_config.name.rsplit(".", 1)
        if not callable(getattr(importlib.import_module(module), func, None)):
            problems.append(f"custom metric {name}: {custom.code_config.name} is not callable")
        if name not in config.criteria:
            problems.append(f"custom metric {name} has no criterion")
    if agent not in SUITES:
        problems.append("not listed in run_evals.SUITES")
    elif not (REPO / "agents" / SUITES[agent] / "__init__.py").is_file():
        problems.append(f"no shim agents/{SUITES[agent]}/__init__.py")
    labels = {}
    if agent.startswith("judge"):
        for case in evalset.eval_cases:
            final = case.conversation[0].final_response
            label = parse_verdict("".join(p.text or "" for p in final.parts)) if final else None
            if label is None:
                problems.append(f"{case.eval_id}: no pass/fail label")
            labels[label] = labels.get(label, 0) + 1
    extra = f", labels {dict(sorted(labels.items(), key=str))}" if labels else ""
    status = "ok  " if not problems else "FAIL"
    print(f"{status}  {agent}: {len(ids)} cases, metrics {sorted(config.criteria)}{extra}")
    for p in problems:
        print(f"        {p}")
    failed += bool(problems)

sys.exit(1 if failed else 0)
