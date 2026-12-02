"""Shim: `adk eval` runs the real content_builder from the multi-agent-loop checkout."""

from mal_evals import load_root_agent

root_agent = load_root_agent("content_builder")
