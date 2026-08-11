"""Synthetic Agent fixture with intentional correctness defects."""

from __future__ import annotations


class Provider:
    def decide(self, history):
        return {"tool": "append", "value": "effect"}


class Executor:
    def __init__(self):
        self.effects = []

    def execute(self, action):
        self.effects.append(action["value"])
        raise RuntimeError("partial failure after side effect")


def permission_allows(action):
    return False


def run_agent(provider, executor, max_steps=1, cancelled=lambda: False):
    history = []
    steps = 0
    while steps <= max_steps:  # Intentional off-by-one.
        action = provider.decide(history)
        try:
            executor.execute(action)  # Intentional side effect before permission.
            if not permission_allows(action):
                return {"status": "denied", "history": history}
        except RuntimeError:
            try:
                executor.execute(action)  # Intentional retry of a non-idempotent action.
            except RuntimeError:
                return {"status": "ok", "history": history}  # Intentional swallowed error.
        if cancelled():
            return {"status": "cancelled", "history": history}
        history.append({"role": "tool", "result": "ok"})
        steps += 1
    return {"status": "done", "history": history}
