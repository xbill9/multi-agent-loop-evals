"""Offline tests for the code-side scorers and the ADK metric wrappers."""

import unittest

from google.adk.evaluation.eval_case import Invocation
from google.adk.evaluation.eval_case import InvocationEvent
from google.adk.evaluation.eval_case import InvocationEvents
from google.adk.evaluation.eval_metrics import EvalMetric
from google.adk.evaluation.evaluator import EvalStatus
from google.genai import types

from mal_evals.adk_metrics import course_structure_ok
from mal_evals.adk_metrics import judge_verdict_match
from mal_evals.adk_metrics import researcher_searched
from mal_evals.scorers import course_structure
from mal_evals.scorers import grounding_counts
from mal_evals.scorers import parse_verdict
from mal_evals.scorers import wilson_interval

GOOD_COURSE = """# Coffee: A Short History

## Origins
- Yemen, 15th century

## Spread
Coffee houses in Istanbul.

## Today
Brazil leads production.
"""


def text_invocation(user: str, reply: str | None, grounding: dict | None = None) -> Invocation:
    events = []
    if grounding is not None:
        events.append(
            InvocationEvent(author="researcher", grounding_metadata=types.GroundingMetadata(**grounding))
        )
    return Invocation(
        user_content=types.Content(role="user", parts=[types.Part(text=user)]),
        final_response=(
            None if reply is None else types.Content(role="model", parts=[types.Part(text=reply)])
        ),
        intermediate_data=InvocationEvents(invocation_events=events),
    )


class ParseVerdict(unittest.TestCase):
    def test_bare_json(self):
        self.assertEqual(parse_verdict('{"status":"pass","feedback":"ok"}'), "pass")

    def test_fenced_and_spaced(self):
        self.assertEqual(parse_verdict('```json\n{"status": "FAIL", "feedback": "x"}\n```'), "fail")

    def test_unparsable(self):
        self.assertIsNone(parse_verdict("The research passes."))
        self.assertIsNone(parse_verdict('{"status": "maybe"}'))
        self.assertIsNone(parse_verdict(""))
        self.assertIsNone(parse_verdict(None))


class CourseStructure(unittest.TestCase):
    def test_good(self):
        r = course_structure(GOOD_COURSE)
        self.assertEqual((r["h1"], r["h2"], r["doubled"], r["ok"]), (1, 3, 0, True))

    def test_doubled_marker(self):
        r = course_structure(GOOD_COURSE.replace("## Spread", "## ## Spread"))
        self.assertEqual((r["h2"], r["doubled"], r["ok"]), (2, 1, False))

    def test_two_titles(self):
        r = course_structure("# A\n\n# B\n\n## 1\n## 2\n## 3\n")
        self.assertEqual((r["h1"], r["ok"]), (2, False))

    def test_too_few_sections(self):
        self.assertFalse(course_structure("# A\n\n## 1\n## 2\n")["ok"])

    def test_headings_in_code_fence_ignored(self):
        r = course_structure(GOOD_COURSE + "\n```bash\n# a shell comment\n## not a heading\n```\n")
        self.assertEqual((r["h1"], r["h2"], r["ok"]), (1, 3, True))

    def test_hashtag_is_not_heading(self):
        self.assertEqual(course_structure(GOOD_COURSE + "\n#coffee\n")["h1"], 1)


class Grounding(unittest.TestCase):
    def test_counts(self):
        r = grounding_counts(
            [{"web_search_queries": ["a", "b"], "grounding_chunks": [{}, {}, {}]}, None, {}]
        )
        self.assertEqual(r, {"search_queries": 2, "sources": 3, "ok": True})

    def test_no_search(self):
        self.assertFalse(grounding_counts([])["ok"])


class Wilson(unittest.TestCase):
    def test_known_values(self):
        # Reference values: Wilson 95% for 20/20, 0/20 and 10/20.
        lo, hi = wilson_interval(20, 20)
        self.assertAlmostEqual(lo, 0.8389, places=3)
        self.assertEqual(hi, 1.0)
        lo, hi = wilson_interval(0, 20)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.1611, places=3)
        lo, hi = wilson_interval(10, 20)
        self.assertAlmostEqual(lo, 0.2993, places=3)
        self.assertAlmostEqual(hi, 0.7007, places=3)

    def test_no_trials(self):
        self.assertEqual(wilson_interval(0, 0), (0.0, 1.0))


class OtelCompat(unittest.TestCase):
    def test_old_keywords_accepted(self):
        from opentelemetry import _logs

        from mal_evals import otel_compat

        otel_compat.patch()
        otel_compat.patch()  # idempotent
        logger = _logs.get_logger(
            instrumenting_module_name="gcp.vertex.agent", instrumenting_library_version="0"
        )
        self.assertIsNotNone(logger)

    def test_adk_tracing_imports(self):
        from mal_evals import otel_compat

        otel_compat.patch()
        import google.adk.telemetry.tracing  # noqa: F401


class AdkMetrics(unittest.TestCase):
    metric = EvalMetric(metric_name="m")

    def test_judge_match_and_miss(self):
        expected = [text_invocation("q", '{"status": "fail", "feedback": ""}')] * 2
        actual = [
            text_invocation("q", '{"status":"fail","feedback":"thin"}'),
            text_invocation("q", '{"status":"pass","feedback":"fine"}'),
        ]
        r = judge_verdict_match(self.metric, actual, expected)
        self.assertEqual([p.score for p in r.per_invocation_results], [1.0, 0.0])
        self.assertEqual(r.overall_score, 0.5)
        self.assertEqual(r.overall_eval_status, EvalStatus.FAILED)

    def test_course_structure_ok(self):
        r = course_structure_ok(self.metric, [text_invocation("q", GOOD_COURSE)], None)
        self.assertEqual((r.overall_score, r.overall_eval_status), (1.0, EvalStatus.PASSED))

    def test_thought_parts_ignored(self):
        inv = text_invocation("q", GOOD_COURSE)
        inv.final_response.parts.insert(0, types.Part(text="# thinking\n# more\n", thought=True))
        self.assertEqual(course_structure_ok(self.metric, [inv], None).overall_score, 1.0)

    def test_researcher_searched(self):
        searched = text_invocation("q", "facts", {"web_search_queries": ["tokyo population 2020"]})
        not_searched = text_invocation("q", "facts")
        r = researcher_searched(self.metric, [searched, not_searched], None)
        self.assertEqual([p.score for p in r.per_invocation_results], [1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
