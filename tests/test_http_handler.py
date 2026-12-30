from pprint import pprint

import pytest

from app.engine.handlers.registry import HandlerRegistry
from app.engine.handlers.http import HTTPHandler
from app.engine.executor import Executor
from app.engine.orchestrator import Orchestrator
from app.engine.schemas import WorkflowDef, TaskDef, RunStatus


@pytest.mark.asyncio
async def test_http_handler_live_httpbin_scenario() -> None:
    registry = HandlerRegistry()
    registry.register("http_request", HTTPHandler())

    executor = Executor(registry)
    orchestrator = Orchestrator(executor)

    workflow = WorkflowDef(
        name="httpbin_live_scenario",
        tasks=[
            TaskDef(
                id="fetch_data",
                type="http_request",
                config={
                    "url": "https://httpbin.org/get",
                    "method": "get",
                    "params": {
                        "city": "Moscow",
                        "units": "metric",
                    },
                    "headers": {
                        "X-Custom-Source": "FlowEngine",
                    }
                },
                depends_on=[]
            ),
            TaskDef(
                id="send_echo",
                type="http_request",
                config={
                    "method": "post",
                    "url": "https://httpbin.org/post",
                    "headers": {
                        "X-Step": "second",
                    },
                    "json": {
                            "received_city": "{{ tasks.fetch_data.output.body.args.city }}",
                            "ip": "{{ tasks.fetch_data.output.body.origin }}",
                    },
                },
                depends_on=["fetch_data"],
            )
        ]
    )

    workflow_run = await orchestrator.run(workflow)

    fetch_run = workflow_run.task_runs["fetch_data"]
    echo_run = workflow_run.task_runs["send_echo"]

    print("\n=== STEP 1: fetch_data output ===")
    pprint(fetch_run.output)

    print("\n=== STEP 2: send_echo resolved_config ===")
    pprint(echo_run.resolved_config)

    print("\n=== STEP 2: send_echo output ===")
    pprint(echo_run.output)

    assert workflow_run.status == RunStatus.SUCCESS

    assert fetch_run.output["status_code"] == 200
    assert echo_run.output["status_code"] == 200

    assert fetch_run.output["body"]["args"] == {"city": "Moscow", "units": "metric"}
    assert fetch_run.output["body"]["headers"]["X-Custom-Source"] == "FlowEngine"

    assert echo_run.output["status_code"] == 200
    assert echo_run.output["body"]["json"]["received_city"] == "Moscow"
    assert echo_run.output["body"]["json"]["ip"] is not None
