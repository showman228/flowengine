# будем спрашивать у dag.py какие задачи готовы к запуску после валидации графа
import asyncio
from collections import deque
from datetime import datetime, UTC
from app.engine.schemas import TaskDef, TaskRun, WorkflowDef, WorkflowRun, RunStatus
from app.engine.dag import Dag
from app.engine.executor import Executor
from app.engine.resolver import Resolver
from app.engine.context import Context

class Orchestrator:
    def __init__(self, executor: Executor) -> None:
        self.executor = executor

    async def run(self, workflow: WorkflowDef) -> WorkflowRun:
        # основной цикл для запуска задач
        dag = Dag(workflow)
        context = Context()
        resolver = Resolver(context)

        workflow_run = WorkflowRun(
            workflow_name=workflow.name,
            status=RunStatus.RUNNING,
            task_runs={
                task.id: TaskRun(task_id=task.id)
                for task in workflow.tasks
            }
        )

        running: dict[asyncio.Task[None], str] = {}
        try: 
            while True:
                ready = dag.get_ready_tasks(workflow_run.task_runs)

                for task_id in ready:
                    task = dag.tasks[task_id]
                    task_run = workflow_run.task_runs[task_id]

                    task_run.status = RunStatus.RUNNING
                    task_run.started_at = datetime.now(UTC)

                    future = asyncio.create_task(
                        self._execute_task(task, task_run, resolver),
                    )

                    running[future] = task_id

                if not running:
                    break

                done, _ = await asyncio.wait(
                    running,
                    return_when=asyncio.FIRST_COMPLETED,
                )

                for future in done:
                    task_id = running.pop(future)

                    future.result()

                    task_run = workflow_run.task_runs[task_id]

                    if task_run.status == RunStatus.SUCCESS:
                        context.set_output(task.id, task_run.output)
                    elif task_run.status == RunStatus.FAILED:
                        self._skip_dependents(
                            task_id,
                            dag,
                            workflow_run,
                        )
        finally:
            for future in running:
                future.cancel()

            await asyncio.gather(
                *running,
                return_exceptions=True,
            )

        has_failed = any(
            task_run.status == RunStatus.FAILED
            for task_run in workflow_run.task_runs.values()
        )

        workflow_run.status = (
            RunStatus.FAILED
            if has_failed
            else RunStatus.SUCCESS
        )

        workflow_run.finished_at = datetime.now(UTC)

        return workflow_run


    async def _execute_task(self, task: TaskDef, task_run: TaskRun, resolver: Resolver) -> None:
        # Метод управляет жизныненными циклами
        try:
            task_run.resolved_config = resolver.resolve_config(task)

            task_run.output = await self.executor.execute(
                task,
                task_run.resolved_config,
            )
            task_run.status = RunStatus.SUCCESS

        except TimeoutError:
            task_run.status = RunStatus.FAILED
            task_run.error = "Task execution timed out"

        except Exception as exc:
            task_run.status = RunStatus.FAILED
            task_run.error = str(exc) or type(exc).__name__

        finally:
            task_run.finished_at = datetime.now(UTC)

    def _skip_dependents(self, task_id: str, dag: Dag, workflow_run: WorkflowRun) -> None:

        queue = deque(dag.dependents[task_id])

        while queue:
            child_id = queue.popleft()
            child_run = workflow_run.task_runs[child_id]

            if child_run.status != RunStatus.PENDING:
                continue

            child_run.status = RunStatus.SKIPPED
            child_run.finished_at = datetime.now(UTC)

            queue.extend(dag.dependents[child_id])