import pytest
from app.engine.context import Context
from app.engine.resolver import Resolver
from app.engine.schemas import TaskDef
from typing import Any
# Представитель {{ task.user.output.name}} приветствует -> 
# Представитель Боб приветствует

@pytest.fixture
def context() -> Context:
    context = Context()

    context.set_output("user", {
        "name": "Alex",
        "age": 25,
        "active": False,
        "empty": None,
        "address": {
            "city": "Москва"
        },
        "roles": ["admin", "user"],
        "raw_template": "{{ tasks.secret.output.token }}",
    })

    context.set_output("secret", {"token": "top-secret"})

    return context


@pytest.fixture
def resolver(context: Context) -> Resolver:
    return Resolver(context)


def make_task(config: dict[str, Any]) -> TaskDef:
    return TaskDef(
        id="notify",
        type="echo",
        config=config,
        depends_on=["user"],
    )

@pytest.mark.parametrize(
    "template_text, expected_error",
    [
        ("{{ tasks.unknown.output.name }}", KeyError),
        ("{{ tasks.user.output.missing }}", KeyError),
        ("Привет, {{ tasks.user.output.missing }}", KeyError),
        ("{{}}", ValueError),
        ("{{ }}", ValueError),
        ("{{ invalid.path }}", ValueError),
        ("{{ tasks.user.output.roles.abc }}", ValueError),
        ("{{ tasks.user.output.roles.99 }}", IndexError),
        ("{{ tasks.user.output.age.field }}", TypeError),
    ],
)
def test_resolver_errors(resolver: Resolver, template_text: str, expected_error: type[Exception]) -> None:
    task = make_task({"field": template_text})

    with pytest.raises(expected_error):
        resolver.resolve_config(task)



@pytest.mark.parametrize(
    "template_text, expected_output",
    [
        ("{{ tasks.user.output.name }}", "Alex"),
        ("{{ tasks.user.output.age }}", 25),
        ("{{ tasks.user.output.active }}", False),
        ("{{ tasks.user.output.empty }}", None),
        ("{{ tasks.user.output.roles }}", ["admin", "user"]),
        ("{{ tasks.user.output.address }}", {"city": "Москва"}),
        ("{{ tasks.user.output.age }}", 25 ),
    ]
)
def test_fullmatch_return_native_type(
        resolver: Resolver,
        template_text: str,
        expected_output: Any
) -> None:
    
    task = make_task({"field": template_text})
    resolved_config = resolver.resolve_config(task)
    assert resolved_config["field"] == expected_output
    assert type(resolved_config["field"]) is type(expected_output)
    

