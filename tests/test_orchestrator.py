import pytest
import asyncio

from typing import Any

from app.engine.executor import Executor
from app.engine.handlers.base import BaseHandler
from app.engine.handlers.registry import HandlerRegistry
from app.engine.orchestrator import Orchestrator
from app.engine.schemas import (
    RunStatus,
    TaskDef,
    WorkflowDef,
)


# Эти обработчики позволяют проверять оркестратор без HTTP-запросов, Telegram и других внешних сервисов.
class EchoHandler(BaseHandler):
    async def execute(self, config: dict[str, Any]) -> Any:
        return config


# Эти обработчики позволяют проверять оркестратор без HTTP-запросов, Telegram и других внешних сервисов.
class FailHandler(BaseHandler):
    async def execute(self, config: dict[str, Any]) -> Any:
        raise ValueError("Something error")


@pytest.fixture
def orchestrator() -> Orchestrator:
    registry = HandlerRegistry()
    # зарегал
    registry.register("echo", EchoHandler())
    registry.register("fail", FailHandler())
    # поставил выполнение задачи
    executor = Executor(registry)

    return Orchestrator(executor)  # дирижер задач

# проверка работы только одной задачи
@pytest.mark.asyncio
async def test_single_task(orchestrator: Orchestrator):
    workflow = WorkflowDef(
        name="single_task",
        tasks=[
            TaskDef(
                id="A",
                type="echo",
                config={"message": "Hello world"},
                depends_on=[],
            )
        ],
    )

    result = await orchestrator.run(workflow)

    assert result.status == RunStatus.SUCCESS
    assert len(result.task_runs) == 1

    task_a = result.task_runs["A"]

    assert task_a.status == RunStatus.SUCCESS
    assert task_a.error is None
    assert task_a.output == {"message": "Hello world"}
    assert task_a.resolved_config == {"message": "Hello world"}
    assert task_a.started_at is not None
    assert task_a.finished_at is not None

# Проверка на последовательность работы задач
@pytest.mark.asyncio
async def test_sequential_execution(orchestrator: Orchestrator):
    workflow = WorkflowDef(
        name="linear_chain",
        tasks=[
            TaskDef(
                id="A",
                type="echo",
                config={"value": 10},
                depends_on=[],
            ),
            TaskDef(
                id="B",
                type="echo",
                config={"value": 20},
                depends_on=["A"],
            ),
            TaskDef(
                id="C",
                type="echo",
                config={"value": 30},
                depends_on=["B"],
            ),
        ]
    )

    result = await orchestrator.run(workflow)

    assert result.status == RunStatus.SUCCESS

    task_a = result.task_runs["A"]
    task_b = result.task_runs["B"]
    task_c = result.task_runs["C"]

    assert task_a.status == RunStatus.SUCCESS
    assert task_b.status == RunStatus.SUCCESS
    assert task_c.status == RunStatus.SUCCESS

    assert task_a.output == {"value": 10}
    assert task_b.output == {"value": 20}
    assert task_c.output == {"value": 30}

    assert task_a.finished_at <= task_b.started_at
    assert task_b.finished_at <= task_c.started_at


@pytest.mark.asyncio
async def test_fail_task_mid(orchestrator: Orchestrator):
    workflow = WorkflowDef(
        name="linear_chain",
        tasks=[
            TaskDef(
                id="A",
                type="echo",
                config={"value": 10},
                depends_on=[],
            ),
            TaskDef(
                id="B",
                type="fail",
                config={"value": 20},
                depends_on=["A"],
            ),
            TaskDef(
                id="C",
                type="echo",
                config={"value": 30},
                depends_on=["B"],
            ),
        ]
    )

    result = await orchestrator.run(workflow)

    assert result.status == RunStatus.FAILED

    a = result.task_runs["A"]
    b = result.task_runs["B"]
    c = result.task_runs["C"]

    assert a.status == RunStatus.SUCCESS
    assert a.output == {"value": 10}
    assert a.error is None

    assert b.status == RunStatus.FAILED
    assert b.output is None
    assert b.error == "Something error"

    assert c.status == RunStatus.SKIPPED
    assert c.output is None
    assert c.error is None


@pytest.mark.asyncio
async def test_independent_branches(orchestrator: Orchestrator):
    workflow = WorkflowDef(
        name="independent_branches",
        tasks=[
            TaskDef(id="A", type="echo", depends_on=[]),
            TaskDef(id="B", type="echo", depends_on=[]),
            TaskDef(id="C", type="fail", depends_on=["A"]),
            TaskDef(id="D", type="echo", depends_on=["B"]),
            TaskDef(id="E", type="echo", depends_on=["C"]),
            TaskDef(id="F", type="echo", depends_on=["D"]),
        ],
    )

    result = await orchestrator.run(workflow)

    statuses = {
        task_id: task_run.status
        for task_id, task_run in result.task_runs.items()
    }

    assert statuses["A"] == RunStatus.SUCCESS
    assert statuses["B"] == RunStatus.SUCCESS
    assert statuses["C"] == RunStatus.FAILED
    assert statuses["D"] == RunStatus.SUCCESS
    assert statuses["E"] == RunStatus.SKIPPED
    assert statuses["F"] == RunStatus.SUCCESS


@pytest.mark.asyncio
async def test_data_passing_between_tasks(
        orchestrator: Orchestrator
) -> None:
    workflow = WorkflowDef(
        name="data_passing",
        tasks=[
            TaskDef(
                id="fetch_user",
                type="echo",
                config={"name": "Alex", "age": 25},
                depends_on=[]
            ),
            TaskDef(
                id="build_greeting",
                type="echo",
                config={
                    "age": "{{ tasks.fetch_user.output.age }}",
                    "text": "Привет, {{ tasks.fetch_user.output.name }}",
                },
                depends_on=["fetch_user"],
            ),
        ],
    )

    workflow_run = await orchestrator.run(workflow)

    assert workflow_run.status == RunStatus.SUCCESS

    greeting_run = workflow_run.task_runs["build_greeting"]

    assert greeting_run.status == RunStatus.SUCCESS
    assert greeting_run.resolved_config == {
        "age": 25,
        "text": "Привет, Alex",
    }
    assert type(greeting_run.resolved_config["age"]) is int
    assert greeting_run.output == {
        "age": 25,
        "text": "Привет, Alex",
    }

@pytest.mark.asyncio
async def test_parallel_branches_merge_outputs(
        orchestrator: Orchestrator
) -> None:
    workflow = WorkflowDef(
        name="diamond_merge",
        tasks=[
            TaskDef(
                id="fetch_user",
                type="echo",
                config={"name": "Alex"},
                depends_on=[],
            ),
            TaskDef(
                id="fetch_order",
                type="echo",
                config={"total": 1500},
                depends_on=[],
            ),
            TaskDef(
                id="merge_summary",
                type="echo",
                config={
                    "summary": "{{ tasks.fetch_user.output.name }}: {{ tasks.fetch_order.output.total }}",
                    "total": "{{ tasks.fetch_order.output.total }}",
                },
                depends_on=["fetch_user", "fetch_order"],
            ),
        ],
    )

    workflow_run = await orchestrator.run(workflow)

    assert workflow_run.status == RunStatus.SUCCESS

    summary_run = workflow_run.task_runs["merge_summary"]

    assert summary_run.status == RunStatus.SUCCESS
    assert summary_run.resolved_config == {
        "summary": "Alex: 1500",
        "total": 1500,
    }

@pytest.mark.asyncio
async def test_resolver_error_fails_task_and_skips_dependents(
        orchestrator: Orchestrator
) -> None:

    workflow = WorkflowDef(
        name="resolver_error",
        tasks=[
            TaskDef(
                id="fetch_user",
                type="echo",
                config={"name": "Alex"},
                depends_on=[],
            ),
            TaskDef(
                id="bad_template",
                type="echo",
                config={"email": "{{ tasks.fetch_user.output.missing }}"},
                depends_on=["fetch_user"],
            ),
            TaskDef(
                id="after_bad",
                type="echo",
                config={"message": "done"},
                depends_on=["bad_template"],
            ),
        ],
    )

    workflow_run = await orchestrator.run(workflow)

    assert workflow_run.status == RunStatus.FAILED
    assert workflow_run.task_runs["fetch_user"].status == RunStatus.SUCCESS

    failed_run = workflow_run.task_runs["bad_template"]

    assert failed_run.status == RunStatus.FAILED
    assert failed_run.error is not None
    assert "missing" in failed_run.error

    skipped_run = workflow_run.task_runs["after_bad"]
    assert skipped_run.status == RunStatus.SKIPPED



@pytest.mark.asyncio
async def test_context_is_isolated_between_runs(
    orchestrator: Orchestrator
) -> None:
    first_workflow = WorkflowDef(
        name="first_run",
        tasks=[
            TaskDef(
                id="fetch_user",
                type="echo",
                config={"name": "Alex"},
                depends_on=[],
            ),
        ],
    )
    second_workflow = WorkflowDef(
        name="second_run",
        tasks=[
            TaskDef(
                id="read_stale_context",
                type="echo",
                config={"name": "{{ tasks.fetch_user.output.name }}"},
                depends_on=[],
            ),
        ],
    )

    first_workflow_run = await orchestrator.run(first_workflow)
    second_workflow_run = await orchestrator.run(second_workflow)

    assert first_workflow_run.status == RunStatus.SUCCESS
    assert second_workflow_run.status == RunStatus.FAILED
    assert second_workflow_run.task_runs["read_stale_context"].status == RunStatus.FAILED

