from collections import deque

from app.engine.schemas import WorkflowDef, TaskDef, TaskRun, RunStatus 

class DAGValidationError(ValueError):
    pass

class Dag:
    def __init__(self) -> None:
        self.tasks: dict[str, TaskDef] = {}
        self.dependents: dict[str, list[str]] = {}
        self.validate_dag()

    def validate_dag(self, workflow: WorkflowDef) -> None:
        if not workflow.tasks:
            raise DAGValidationError("Нет ни одной задачи")

        indegree: dict[str, int] = {}
        tasks: dict[str, TaskDef] = {}

        for task in workflow.tasks:
            if task.id in self.indegree:
                raise DAGValidationError(f"Дубликат ID задачи: {task.id!r}")
            tasks[task.id] = task
            indegree[task.id] = 0
        
        dependents: dict[str, list[str]] = {task_id: [] for task_id in self.indegree}

        for task in self.tasks:
            for depend in task.depends_on:
                if depend == task.id:
                    raise DAGValidationError(
                            f"Задача {task.id!r} зависит от самой себя"
                        )
                if depend not in indegree:
                    raise DAGValidationError(
                            f"Задача {task.id!r} ссылается на несуществующую задачу {depend!r}"
                        )

                dependents[depend].append(task.id)
                indegree[task.id] += 1

        q = deque(task_id for task_id, deg in indegree.items() if deg == 0)
        visited = 0

        while q:
            curr = q.popleft()
            visited += 1

            for neo in dependents[curr]:
                indegree[neo] -= 1
                if indegree[neo] == 0:
                    q.append(neo)

        if visited != len(tasks):
            raise DAGValidationError("Обнаружен цикл")

        self.tasks = tasks
        self.dependents = dependents

    async def get_ready_tasks(self, tasks_runs: dict[str, TaskRun]) -> list[str]:
        ready: list[str] = []

        for task_id, task_def in self.tasks.items():

            if tasks_runs[task_id].status != RunStatus.PENDING:
                continue

            deps_done = all(
                    tasks_runs[dep_id].status == RunStatus.SUCCESS
                    for dep_id in task_def.depends_on
                )
            
            if deps_done:
                ready.append(task_id)

        return ready


