# храним результаты после выполнения задач
from typing import Any


class Context:
    def __init__(self) -> None:
        self.store: dict[str, Any] = {}

    def set_output(self, task_id: str, output: Any) -> None:
        self.store[task_id] = output

    def get_output(self, task_id: str) -> Any:
        return self.store[task_id]

    # добираемся до полследнего элемента: {{ task.user.output.name }} -> нужно добраться до name
    def get(self, path: str) -> Any:
        parts = path.split(".")
        if (
            len(parts) < 3
            or parts[0] != "tasks"
            or parts[2] != "output"
            or not all(parts)
        ):
            raise ValueError(f"Неверный путь: {path}")

        task_id = parts[1]
        curr = self.get_output(task_id)

        for elem in parts[3:]:

            if isinstance(curr, dict):
                if elem not in curr:
                    raise KeyError(f"Ключ '{elem}' не найден на пути '{path}'")
                curr = curr[elem]

            elif isinstance(curr, list):
                if not elem.isdecimal():
                    raise ValueError(f"Некорректный индекс {elem}")
                idx = int(elem)

                if not(0 <= int(elem) < len(curr)):
                    raise IndexError(f"Индекс {elem} вышел за границы массива")
                
                curr = curr[idx]

            else:
                raise TypeError(f"Невозможно получить '{elem}' из типа {type(curr).__name__}")
        
        return curr
                