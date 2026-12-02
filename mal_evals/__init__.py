"""Evals for the multi-agent-loop agents: loader, code-side scorers, ADK metrics."""

import importlib.util
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_AGENTS_DIR = REPO.parent / "multi-agent-loop" / "codelab-complete" / "agents"


def agents_dir() -> Path:
    """The real agents: $AGENTS_DIR, or the sibling multi-agent-loop checkout."""
    return Path(os.environ.get("AGENTS_DIR") or DEFAULT_AGENTS_DIR).resolve()


def load_root_agent(name: str):
    """Import <agents_dir>/<name>/agent.py from the multi-agent-loop checkout.

    The agent folders there have an __init__.py that does not import agent.py,
    which `adk eval` needs, so each folder under agents/ here is a two-line
    shim that calls this. Nothing is copied: the eval runs the real file.
    """
    path = agents_dir() / name / "agent.py"
    if not path.is_file():
        raise FileNotFoundError(
            f"{path} not found. Run `make agents` to clone multi-agent-loop next to "
            "this repo, or set AGENTS_DIR."
        )
    module_name = f"mal_agent_{name}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module.root_agent
