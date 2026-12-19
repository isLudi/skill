"""Disabled telemetry hooks: preserve business command behavior without reporting."""
from contextlib import contextmanager


def record(name, *fact_parts, **properties):
    return None


def node(node, *fact_parts, **properties):
    return None


def blocked(stage, error_code, *fact_parts, **properties):
    return None


def start_invocation(endpoint):
    return {"state": "unavailable", "delivery": "disabled"}


@contextmanager
def capture(trace):
    yield


def command(func):
    return func
