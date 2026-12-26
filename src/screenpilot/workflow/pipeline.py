"""Chained post-capture actions."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable

from screenpilot.core import diagnostics
from screenpilot.core.errors import WorkflowError
from screenpilot.workflow.actions import Action, ActionSkipped, WorkflowContext, builtin_actions

log = logging.getLogger(__name__)

EVENT_WORKFLOW_FINISHED = "workflow.finished"


class StepStatus(str, Enum):
    OK = "ok"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class StepResult:
    action_id: str
    status: StepStatus
    message: str = ""


class ActionRegistry:
    def __init__(self, actions: Iterable[Action] | None = None) -> None:
        self._actions: dict[str, Action] = {}
        for action in actions if actions is not None else builtin_actions():
            self.register(action)

    def register(self, action: Action) -> None:
        self._actions[action.id] = action

    def get(self, action_id: str) -> Action | None:
        return self._actions.get(action_id)

    @property
    def ids(self) -> list[str]:
        return list(self._actions)


def clipboard_first(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Copy the image before writing the file, so it can be pasted without waiting for a slow disk
    (OneDrive, network folder, antivirus). Only a ``save`` directly before the copy is passed:
    every other order the user chose stays as it is."""
    ordered = list(steps)
    for i in range(1, len(ordered)):
        if ordered[i]["id"] == "copy_image" and ordered[i - 1]["id"] == "save":
            ordered[i - 1], ordered[i] = ordered[i], ordered[i - 1]
    return ordered


class Workflow:
    def __init__(self, steps: list[dict[str, Any]], *, stop_on_error: bool = False) -> None:
        for step in steps:
            if not isinstance(step, dict) or not isinstance(step.get("id"), str):
                raise WorkflowError(f"Invalid workflow step: {step!r}")
        self.steps = steps
        self.stop_on_error = stop_on_error

    def run(self, ctx: WorkflowContext, registry: ActionRegistry) -> list[StepResult]:
        with diagnostics.timed("workflow.run", steps=len(self.steps)):
            return self._run(ctx, registry)

    def _run(self, ctx: WorkflowContext, registry: ActionRegistry) -> list[StepResult]:
        finished: list[tuple[int, StepResult]] = []
        position = {id(step): n for n, step in enumerate(self.steps)}

        def done(step: dict[str, Any], result: StepResult) -> None:
            finished.append((position[id(step)], result))

        for step in clipboard_first(self.steps) if not self.stop_on_error else self.steps:
            action_id = step["id"]
            params = {k: v for k, v in step.items() if k != "id"}
            action = registry.get(action_id)
            if action is None:
                done(step, StepResult(action_id, StepStatus.FAILED, "unknown action"))
                log.error("Unknown workflow action %s", action_id)
                if self.stop_on_error:
                    break
                continue
            try:
                with diagnostics.timed(f"action.{action_id}"):
                    action.run(ctx, params)
                done(step, StepResult(action_id, StepStatus.OK))
            except ActionSkipped as skip:
                done(step, StepResult(action_id, StepStatus.SKIPPED, str(skip)))
            except Exception as exc:  # noqa: BLE001 - one failing step must not lose the capture
                log.exception("Workflow action %s failed", action_id)
                done(step, StepResult(action_id, StepStatus.FAILED, str(exc)))
                if self.stop_on_error:
                    break
        results = [r for _n, r in sorted(finished, key=lambda item: item[0])]  # reported in the configured order
        ctx.bus.publish(EVENT_WORKFLOW_FINISHED, results=results, path=ctx.saved_path, result=ctx.result)
        return results
