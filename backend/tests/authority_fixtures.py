"""Explicit synthetic owner boundary for isolated execution tests, never production."""

from types import SimpleNamespace
import time
import uuid

from adix.agent.tools import TOOL_SCHEMAS
from test_task_spec_persistence import payload, spec


class SyntheticOwnedReviews:
    def __init__(self):
        self.pending = None

    def consume_authorized_review(self, review, action):
        if review is not self.pending or not review.authorization_ready or review.action != action:
            raise PermissionError("No accepted backend owner evidence.")
        self.pending = None
        return review


def scoped_authority(workspace, *, task_id="task_fixture", project_id="project_fixture",
                     goal="Fixture goal", task_spec=None, store=None, runner=None,
                     allowed_tools=None, max_steps=12, ttl_seconds=600, clock=None,
                     state=None):
    from adix.agent.authority import GoalAuthorityRegistry, goal_action

    state = state if state is not None else {"profile": "synthetic-profile", "generation": 0}
    owned = SyntheticOwnedReviews()
    clock = clock or time.monotonic
    if task_spec is None:
        value = payload()
        value["execution_mode"] = "legacy"
        value["acceptance_criteria"] = [{"id": "legacy_template_structure", "description": "Observe a draft's bounded file structure; runtime behavior is untested."}]
        task_spec = spec(value)
    elif isinstance(task_spec, dict):
        task_spec = spec(task_spec)
    registry = GoalAuthorityRegistry(
        workspace, owned, current_profile=lambda: state["profile"],
        cancel_generation=(lambda: runner.cancel_generation) if runner else lambda: state["generation"],
        task_lookup=store.get_task if store else None, clock=clock,
    )
    review = SimpleNamespace(
        request_id=str(uuid.uuid4()), text=goal, profile_revision=state["profile"],
        issued_monotonic=clock(), authorization_ready=True,
        action=goal_action(task_id, project_id, goal, task_spec),
    )
    owned.pending = review
    authority = registry.issue(
        review, task_id=task_id, project_id=project_id, goal=goal, task_spec=task_spec,
        allowed_tools=frozenset(TOOL_SCHEMAS if allowed_tools is None else allowed_tools),
        max_steps=max_steps, ttl_seconds=ttl_seconds,
    )
    return registry, authority


def grant_runner_task(runner, task, **kwargs):
    registry, authority = scoped_authority(
        runner.workspace, task_id=task["id"], project_id=runner.project_id_for(task),
        goal=task["title"], task_spec=task.get("spec"), store=runner.store, runner=runner, **kwargs,
    )
    runner.submit_authority(authority)
    return registry, authority


def create_authorized_task(runner, title, **kwargs):
    task = runner.store.create_task(title, **kwargs)
    grant_runner_task(runner, task)
    return task


async def run_scoped_goal(engine, *, criterion_id="artifact_write", **kwargs):
    value = payload()
    value["acceptance_criteria"] = [{"id": criterion_id, "description": "Observe the explicitly limited fixture criterion."}]
    registry, authority = scoped_authority(
        engine.workspace, task_id=kwargs["task_id"], project_id=kwargs["project_id"], goal=kwargs["goal"],
        store=engine.store, allowed_tools=kwargs.get("allowed_tools"), max_steps=kwargs.get("max_steps", 12),
        task_spec=spec(value),
    )
    return await engine.run_goal(authority=authority, **kwargs)
