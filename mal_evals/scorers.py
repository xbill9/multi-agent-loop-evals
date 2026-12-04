"""Code-side scorers. Pure functions on text, so they are unit-tested offline.

Every count and verdict an eval reports comes from here, never from a model.
"""

import json
import re

_FENCE = re.compile(r"^\s*(```|~~~)")
# "## ## Module 1" or "# # Title": a heading marker repeated after the first one,
# seen in content builder output (multi-agent-loop NOTES.md, 2026-11-25).
_DOUBLED = re.compile(r"^#{1,6}[ \t]+#{1,6}([ \t]|$)")
_JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


def parse_verdict(text: str | None) -> str | None:
    """Return "pass" or "fail" from the judge's JSON reply, or None if unparsable.

    The judge has an output_schema, so its reply should be a bare JSON object;
    a fenced or prefixed object is also accepted, and anything else is None.
    """
    if not text:
        return None
    for candidate in (text.strip(), *_JSON_OBJECT.findall(text)):
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            status = str(data.get("status", "")).strip().lower()
            if status in ("pass", "fail"):
                return status
    return None


def heading_lines(markdown: str) -> list[str]:
    """Lines that are markdown headings, skipping fenced code blocks."""
    lines = []
    in_fence = False
    for line in markdown.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence and re.match(r"^#{1,6}([ \t]|$)", line):
            lines.append(line)
    return lines


def course_structure(markdown: str | None, min_sections: int = 3) -> dict:
    """Check the content builder's formatting rules on its markdown.

    ok means: exactly one `#` title, at least `min_sections` `##` sections, and
    no heading with a doubled marker.
    """
    headings = heading_lines(markdown or "")
    h1 = [h for h in headings if re.match(r"^#[ \t]", h) and not _DOUBLED.match(h)]
    h2 = [h for h in headings if re.match(r"^##[ \t]", h) and not _DOUBLED.match(h)]
    doubled = [h for h in headings if _DOUBLED.match(h)]
    problems = []
    if len(h1) != 1:
        problems.append(f"{len(h1)} '#' titles, expected 1")
    if len(h2) < min_sections:
        problems.append(f"{len(h2)} '##' sections, expected at least {min_sections}")
    if doubled:
        problems.append(f"{len(doubled)} doubled heading markers: {doubled[:3]}")
    return {
        "h1": len(h1),
        "h2": len(h2),
        "doubled": len(doubled),
        "ok": not problems,
        "problems": problems,
    }


def grounding_counts(grounding_metadatas: list[dict]) -> dict:
    """Count Google Search use from the events' grounding metadata.

    google_search is a model-side tool: Gemini runs it, so no function_call
    reaches the event stream and a tool trajectory cannot see it. The search
    shows up as grounding metadata instead: queries sent and web sources cited.
    Each item is a GroundingMetadata dumped to a dict (snake_case keys).
    """
    queries = 0
    chunks = 0
    for gm in grounding_metadatas:
        if not gm:
            continue
        queries += len(gm.get("web_search_queries") or [])
        chunks += len(gm.get("grounding_chunks") or [])
    return {"search_queries": queries, "sources": chunks, "ok": queries > 0}


def wilson_interval(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials, as (low, high).

    Used for per-case pass rates over repeated runs: with 20 runs, 20 of 20
    still leaves a low end near 0.84, which is the point of reporting it.
    """
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))
