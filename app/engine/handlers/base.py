from abc import ABC, abstractmethod
from typing import Any

class BaseHandler(ABC):
    @abstractmethod
    async def execute(self, config: dict[str, Any]) -> Any:
        pass