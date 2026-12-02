"""ADK custom metrics that wrap the code-side scorers.

Each function has the signature `adk eval` calls a custom metric with, and is
named in an agent's test_config.json under `custom_metrics`. A metric scores
1.0 or 0.0 per invocation; the case passes when the mean meets the threshold
in `criteria`.
"""


from google.adk.evaluation.eval_case import ConversationScenario
from google.adk.evaluation.eval_case import Invocation
from google.adk.evaluation.eval_case import InvocationEvents
from google.adk.evaluation.eval_metrics import EvalMetric
from google.adk.evaluation.evaluator import EvalStatus
from google.adk.evaluation.evaluator import EvaluationResult
from google.adk.evaluation.evaluator import PerInvocationResult

from mal_evals.scorers import course_structure
from mal_evals.scorers import grounding_counts
from mal_evals.scorers import parse_verdict


def response_text(invocation: Invocation | None) -> str:
    """The final response's text, without thought parts."""
    if invocation is None or invocation.final_response is None:
        return ""
    parts = invocation.final_response.parts or []
    return "".join(p.text for p in parts if p.text and not p.thought)


def grounding_metadatas(invocation: Invocation) -> list[dict]:
    data = invocation.intermediate_data
    if not isinstance(data, InvocationEvents):
        return []
    return [
        e.grounding_metadata.model_dump(exclude_none=True)
        for e in data.invocation_events
        if e.grounding_metadata is not None
    ]


def _result(actual: list[Invocation], expected, scores: list[float]) -> EvaluationResult:
    per = []
    for i, (inv, score) in enumerate(zip(actual, scores, strict=True)):
        per.append(
            PerInvocationResult(
                actual_invocation=inv,
                expected_invocation=expected[i] if expected else None,
                score=score,
                eval_status=EvalStatus.PASSED if score >= 1.0 else EvalStatus.FAILED,
            )
        )
    overall = sum(scores) / len(scores) if scores else None
    return EvaluationResult(
        overall_score=overall,
        overall_eval_status=(
            EvalStatus.NOT_EVALUATED
            if overall is None
            else EvalStatus.PASSED
            if overall >= 1.0
            else EvalStatus.FAILED
        ),
        per_invocation_results=per,
    )


def judge_verdict_match(
    eval_metric: EvalMetric,
    actual_invocations: list[Invocation],
    expected_invocations: list[Invocation] | None,
    conversation_scenario: ConversationScenario | None = None,
) -> EvaluationResult:
    """1.0 when the judge's status equals the labeled status in the evalset."""
    scores = []
    for i, inv in enumerate(actual_invocations):
        want = parse_verdict(response_text(expected_invocations[i])) if expected_invocations else None
        got = parse_verdict(response_text(inv))
        scores.append(1.0 if want is not None and got == want else 0.0)
    return _result(actual_invocations, expected_invocations, scores)


def course_structure_ok(
    eval_metric: EvalMetric,
    actual_invocations: list[Invocation],
    expected_invocations: list[Invocation] | None,
    conversation_scenario: ConversationScenario | None = None,
) -> EvaluationResult:
    """1.0 when the course has one # title, >= 3 ## sections, no doubled markers."""
    scores = [1.0 if course_structure(response_text(inv))["ok"] else 0.0 for inv in actual_invocations]
    return _result(actual_invocations, expected_invocations, scores)


def researcher_searched(
    eval_metric: EvalMetric,
    actual_invocations: list[Invocation],
    expected_invocations: list[Invocation] | None,
    conversation_scenario: ConversationScenario | None = None,
) -> EvaluationResult:
    """1.0 when the reply carries Google Search grounding (at least one query)."""
    scores = [1.0 if grounding_counts(grounding_metadatas(inv))["ok"] else 0.0 for inv in actual_invocations]
    return _result(actual_invocations, expected_invocations, scores)
