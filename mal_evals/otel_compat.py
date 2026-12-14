"""Compatibility patch: google-adk 2.16.1 with opentelemetry-api 1.46.

opentelemetry-api 1.46 renamed get_logger's first parameter from
`instrumenting_module_name` to `name` (and `instrumenting_library_version` to
`version`). google-adk 2.16.1 still passes the old keywords at import time in
google/adk/telemetry/tracing.py, so `adk eval` dies with
"TypeError: get_logger() got an unexpected keyword argument
'instrumenting_module_name'". Both packages are at their latest release, so the
old keywords are mapped onto the new ones here instead of pinning either back.
Remove once google-adk passes `name=`.
"""

import functools

_RENAMED = {"instrumenting_module_name": "name", "instrumenting_library_version": "version"}


def _accept_old_keywords(fn):
    if getattr(fn, "_mal_evals_patched", False):
        return fn

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        for old, new in _RENAMED.items():
            if old in kwargs and new not in kwargs:
                kwargs[new] = kwargs.pop(old)
        return fn(*args, **kwargs)

    wrapper._mal_evals_patched = True
    return wrapper


def patch() -> bool:
    """Make opentelemetry's get_logger accept the pre-1.46 keywords. True if patched."""
    import inspect

    from opentelemetry import _logs

    if "instrumenting_module_name" in inspect.signature(_logs.get_logger).parameters:
        return False
    _logs.get_logger = _accept_old_keywords(_logs.get_logger)
    return True
