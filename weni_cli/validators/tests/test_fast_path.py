import pytest

from weni_cli.validators.agent_definition import format_definition, validate_tool_fast_path

CONTEXT = "Agent 'a': tool 't'"


@pytest.mark.parametrize(
    "block",
    [
        {"enabled": True},
        {"enabled": False, "final": True},
        {"enabled": True, "final": True, "read_only": True, "timeout_ms": 8000},
        {"enabled": True, "timeout_ms": 100},
        {"enabled": True, "timeout_ms": 30000},
    ],
)
def test_valid_blocks(block):
    assert validate_tool_fast_path(CONTEXT, block) is None


@pytest.mark.parametrize(
    "block, message",
    [
        ("yes", "'fast_path' must be an object"),
        ({}, "missing required field 'enabled'"),
        ({"enabled": "true"}, "'fast_path.enabled' must be a bool"),
        ({"enabled": True, "final": 1}, "'fast_path.final' must be a bool"),
        ({"enabled": True, "timeout_ms": True}, "'fast_path.timeout_ms' must be a int"),
        ({"enabled": True, "timeout_ms": 50}, "between 100 and 30000"),
        ({"enabled": True, "route": {}}, "unknown fields ['route']"),
    ],
)
def test_invalid_blocks(block, message):
    error = validate_tool_fast_path(CONTEXT, block)

    assert error is not None
    assert error.startswith(CONTEXT)
    assert message in error


def test_the_block_is_pushed_with_its_tool_only_when_declared():
    definition = {
        "agents": {
            "shop": {
                "name": "Shop",
                "tools": [
                    {"search": {"name": "Search", "fast_path": {"enabled": True, "final": True}}},
                    {"cart": {"name": "Cart"}},
                ],
            }
        }
    }

    tools = format_definition(definition)["agents"]["shop"]["tools"]

    assert tools[0]["fast_path"] == {"enabled": True, "final": True}
    assert "fast_path" not in tools[1]
