from copy import deepcopy
import re
from typing import Any

from app.engine.context import Context
from app.engine.schemas import TaskDef

# достаем строку {{ ... }} и вместо нее подставляем значения 
class Resolver:
    PATTERN = re.compile(r"\{\{\s*([^{}]*?)\s*\}\}")

    def __init__(self, context: Context) -> None:
        self.context = context

    # проходимся по конфигу и меняем значение
    def resolve_config(self, task: TaskDef) -> dict[str, Any]:
        return {
            key: self._resolve_value(value)
            for key, value in task.config.items()
        }

    # рекурсивно прохожу по каждому значения конфига, и возвращаю по типу данных соотвественную функицю с значением
    def _resolve_value(self, value: Any) -> Any:
        if isinstance(value, str):
            return self._resolve_string(value)
        if isinstance(value, list):
            return [self._resolve_value(item) for item in value]
        if isinstance(value, dict):
            return {
                key: self._resolve_value(item)
                for key, item in value.items()
            }
        return value

    # меняю значение 
    def _resolve_string(self, raw_text: str) -> Any:

        def resolve_template_match(template_match: re.Match[str]) -> str:
            context_path = template_match.group(1).strip()
            resolved_value = self.context.get(context_path)
            return str(resolved_value)
    
        if "{{" not in raw_text:
            return raw_text

        full_match = self.PATTERN.fullmatch(raw_text)
        if full_match:
            context_path = full_match.group(1).strip()
            return deepcopy(self.context.get(context_path))

        return self.PATTERN.sub(resolve_template_match, raw_text)

    
