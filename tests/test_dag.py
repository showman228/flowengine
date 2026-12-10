import pytest

from app.engine.dag import Dag, DAGValidationError
from app.engine.schemas import RunStatus, TaskDef, TaskRun, WorkflowDef


def wf(*tasks: tuple[str, list[str]]) -> WorkflowDef:
    return WorkflowDef(
        name="test",
        tasks=[TaskDef(id=i, type="noop", depends_on=deps) for i, deps in tasks],
    )


def runs(**statuses: RunStatus) -> dict[str, TaskRun]:
    return {k: TaskRun(task_id=k, status=s) for k, s in statuses.items()}


# ---------- valid graphs ----------

def test_single_task():
    dag = Dag(wf(("a", [])))
    assert list(dag.tasks) == ["a"]
    assert dag.dependents == {"a": []}


def test_linear_chain():
    dag = Dag(wf(("a", []), ("b", ["a"]), ("c", ["b"])))
    assert dag.dependents == {"a": ["b"], "b": ["c"], "c": []}


def test_diamond():
    dag = Dag(wf(("a", []), ("b", ["a"]), ("c", ["a"]), ("d", ["b", "c"])))
    assert dag.dependents["a"] == ["b", "c"]
    assert dag.dependents["b"] == ["d"]
    assert dag.dependents["c"] == ["d"]


def test_multiple_roots():
    dag = Dag(wf(("a", []), ("b", []), ("c", ["a", "b"])))
    assert set(dag.tasks) == {"a", "b", "c"}


def test_order_independent():
    # зависимость объявлена раньше самой задачи
    Dag(wf(("b", ["a"]), ("a", [])))


# ---------- invalid graphs ----------

def test_empty():
    with pytest.raises(DAGValidationError, match="Нет ни одной задачи"):
        Dag(wf())


def test_duplicate_id():
    with pytest.raises(DAGValidationError, match="Дубликат"):
        Dag(wf(("a", []), ("a", [])))


def test_self_dependency():
    with pytest.raises(DAGValidationError, match="самой себя"):
        Dag(wf(("a", ["a"])))


def test_missing_dependency():
    with pytest.raises(DAGValidationError, match="несуществующую"):
        Dag(wf(("a", ["ghost"])))


def test_cycle_two():
    with pytest.raises(DAGValidationError, match="цикл"):
        Dag(wf(("a", ["b"]), ("b", ["a"])))


def test_cycle_three():
    with pytest.raises(DAGValidationError, match="цикл"):
        Dag(wf(("a", ["c"]), ("b", ["a"]), ("c", ["b"])))


def test_cycle_next_to_valid_branch():
    with pytest.raises(DAGValidationError, match="цикл"):
        Dag(wf(("root", []), ("ok", ["root"]), ("x", ["y"]), ("y", ["x"])))


# ---------- get_ready_tasks ----------

def test_ready_only_roots_initially():
    dag = Dag(wf(("a", []), ("b", ["a"]), ("c", [])))
    r = runs(a=RunStatus.PENDING, b=RunStatus.PENDING, c=RunStatus.PENDING)
    assert dag.get_ready_tasks(r) == ["a", "c"]


def test_ready_after_parent_success():
    dag = Dag(wf(("a", []), ("b", ["a"])))
    r = runs(a=RunStatus.SUCCESS, b=RunStatus.PENDING)
    assert dag.get_ready_tasks(r) == ["b"]


def test_not_ready_if_parent_failed():
    dag = Dag(wf(("a", []), ("b", ["a"])))
    r = runs(a=RunStatus.FAILED, b=RunStatus.PENDING)
    assert dag.get_ready_tasks(r) == []


def test_ready_skips_non_pending():
    dag = Dag(wf(("a", []), ("b", [])))
    r = runs(a=RunStatus.RUNNING, b=RunStatus.SUCCESS)
    assert dag.get_ready_tasks(r) == []
