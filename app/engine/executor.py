# отвечает за выполнение конкретной одной задачи
import asyncio
from typing import Any

from app.engine.handlers.registry import HandlerRegistry
from app.engine.schemas import TaskDef


class Executor:
    def __init__(self, registry: HandlerRegistry, timeout: float = 30.0):
        self.registry = registry
        self.timeout = timeout

    async def execute(self, task: TaskDef, resolved_config: dict[str, Any]) -> Any:
        handler = self.registry.get(task_type=task.type)

        async with asyncio.timeout(self.timeout):
            return await handler.execute(resolved_config)



