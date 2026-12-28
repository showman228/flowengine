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

    context.set_output(
        "user",
        {
            "name": "Alex",
            "age": 25,
            "active": False,
            "empty": None,
            "address": {"city": "Москва"},
            "roles": ["admin", "user"],
            "raw_template": "{{ tasks.secret.output.token }}",
        },
    )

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
def test_resolver_errors(
    resolver: Resolver, template_text: str, expected_error: type[Exception]
) -> None:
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
        ("{{   tasks.user.output.age   }}", 25),
    ],
)
def test_fullmatch_return_native_type(
    resolver: Resolver, template_text: str, expected_output: Any
) -> None:

    task = make_task({"field": template_text})
    resolved_config = resolver.resolve_config(task)
    assert resolved_config["field"] == expected_output
    assert type(resolved_config["field"]) is type(expected_output)


@pytest.mark.parametrize(
    "template_text, expected_output",
    [
        ("Привет, {{ tasks.user.output.name }}", "Привет, Alex"),
        (
            "{{ tasks.user.output.name }} ({{ tasks.user.output.age }}) из {{ tasks.user.output.address.city }}",
            "Alex (25) из Москва",
        ),
        (" {{ tasks.user.output.age }} ", " 25 "),
        ("{{ tasks.user.output.name", "{{ tasks.user.output.name"),
    ],
)
def test_embedded_templates_in_string(
    resolver: Resolver, template_text: str, expected_output: str
) -> None:
    task = make_task({"message": template_text})

    resolved_config = resolver.resolve_config(task)

    assert resolved_config["message"] == expected_output
    assert isinstance(resolved_config["message"], str)


def test_nested_structures_and_primitives(resolver: Resolver) -> None:

    task = make_task(
        {
            "headers": {
                "X-City": "{{ tasks.user.output.address.city }}",
                "X-Static": "value",
            },
            "items": [
                "plain",
                "{{ tasks.user.output.roles.0 }}",
                {"age": "{{ tasks.user.output.age }}"},
            ],
            "retries": 3,
            "enabled": True,
            "empty_field": None,
            "nested_empty": {},
        }
    )

    resolved_config = resolver.resolve_config(task)

    assert resolved_config == {
        "headers": {
            "X-City": "Москва",
            "X-Static": "value",
        },
        "items": [
            "plain",
            "admin",
            {"age": 25},
        ],
        "retries": 3,
        "enabled": True,
        "empty_field": None,
        "nested_empty": {},
    }


def test_resolved_config_does_not_mutate_context_or_task(
    context: Context, resolver: Resolver
) -> None:
    task = make_task(
        {
            "roles": "{{ tasks.user.output.roles }}",
            "address": "{{ tasks.user.output.address }}",
        }
    )

    resolved_config = resolver.resolve_config(task)

    resolved_config["roles"].append("guest")
    resolved_config["address"]["city"] = "Казань"

    stored_user_output = context.get_output("user")

    assert stored_user_output["roles"] == ["admin", "user"]
    assert stored_user_output["address"]["city"] == "Москва"
    assert task.config == {
        "roles": "{{ tasks.user.output.roles }}",
        "address": "{{ tasks.user.output.address }}",
    }



@pytest.mark.parametrize(
        "template_text, expected_text",
        [
            ("{{ tasks.user.output.raw_template }}", "{{ tasks.secret.output.token }}"),
        (
            "Значение: {{ tasks.user.output.raw_template }}",
            "Значение: {{ tasks.secret.output.token }}",
        ),
    ],
)
def test_no_recursive_template_resolution(
        resolver: Resolver,
        template_text: str,
        expected_text: str,
) -> None:
    task = make_task({"text": template_text})

    resolved_config = resolver.resolve_config(task)

    assert resolved_config["text"] == expected_text