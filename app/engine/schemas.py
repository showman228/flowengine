from datetime import datetime, UTC
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4
from pydantic import BaseModel, Field

class RunStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class TaskDef(BaseModel):
    id: str
    type: str
    config: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str]

class TaskRun(BaseModel):
    task_id: str
    status: RunStatus = RunStatus.PENDING
    resolved_config: dict[str, Any] = Field(default_factory=dict)
    output: Any = None
    error: str | None = None
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None

class WorkflowDef(BaseModel):
    name: str
    tasks: list[TaskDef]

class WorkflowRun(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    workflow_name: str
    status: RunStatus = RunStatus.PENDING
    task_runs: dict[str, TaskRun] = Field(default_factory=dict)
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: datetime | None = None

