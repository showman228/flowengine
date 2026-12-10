# будем спрашивать у dag.py какие задачи готовы к запуску после валидации графа
from app.engine.schemas import TaskDef, TaskRun
from app.engine.dag import Dag

class Orchestrator:
    def __init__(self):
        pass