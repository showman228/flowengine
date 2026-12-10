from app.engine.handlers.base import BaseHandler

class HandlerNotFoundError(KeyError):
    pass

class HandlerRegistry:
    def __init__(self):
        self._handlers: dict[str, BaseHandler] = {}

    def register(self, task_type: str, handler: BaseHandler) -> None:
        if task_type in self._handlers:
            raise ValueError("Данный тип уже есть в handlers")
        self._handlers[task_type] = handler

    def get(self, task_type: str) -> BaseHandler:
        if task_type not in self._handlers:
            raise HandlerNotFoundError("Такого типа нет")
        return self._handlers[task_type]
        



    