import pytest
from app.engine.context import Context


@pytest.fixture
def ctx() -> Context:
    context = Context()

    context.set_output("user", {
        "name": "Alex",
        "age": 25,
        "active": False,
        "address": {
            "city": "Москва"
        },
        "roles": ["admin", "user"]
    })

    return context

def test_context(ctx: Context):
    assert ctx.get("tasks.user.output.name") == "Alex"
    assert ctx.get("tasks.user.output.age") == 25
    assert ctx.get("tasks.user.output.active") is False
    assert ctx.get("tasks.user.output.address.city") == "Москва"
    assert ctx.get("tasks.user.output.roles.0") == "admin"
    assert ctx.get("tasks.user.output.roles.1") == "user"
    assert ctx.get("tasks.user.output") == ctx.get_output("user")

@pytest.mark.parametrize("path", [
        "tasks.unknown.output",
        "tasks.user.output.unknown",
    ])
def test_missing_key(ctx: Context, path: str):
    with pytest.raises(KeyError):
        ctx.get(path)

@pytest.mark.parametrize("path", [
    "wrong.user.output",
    "tasks.user.config",
    "tasks..output",
    "tasks.user.output.",
    "tasks.user.output.roles.abc",
    "tasks.user.output.roles.-1",
    "tasks.user.output.roles.+1",
])
def test_invalid_path(ctx: Context, path: str):
    with pytest.raises(ValueError):
        ctx.get(path)

def test_other_errors_context(ctx: Context):
    with pytest.raises(TypeError):
        ctx.get("tasks.user.output.age.name")

    with pytest.raises(IndexError):
        ctx.get("tasks.user.output.roles.10")

    with pytest.raises(ValueError):
        ctx.get("invalid.path")

