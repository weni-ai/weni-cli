"""Shared helpers for the ``vpc_profile`` command-flow tests.

The flows stub only the HTTP boundary (``requests_mock``) and ``Store``. The real validator, packager, handler and
``CLIClient`` run, so the request the server would receive is the request the test reads.
"""

import json
from email.parser import BytesParser
from email.policy import default

from tests.channel_flow_support import BASE_URL, install_store, panel_text, run_cli  # noqa: F401

AGENTS_URL = f"{BASE_URL}/api/v1/agents"
RUNS_URL = f"{BASE_URL}/api/v1/runs"

# The text of the refusals. Rich reads `[a-z]` as a style tag, so a message that lost it was printed through markup.
PATTERN = "[a-z][a-z0-9_-]{0,31}"
INVALID_VALUE_MESSAGE = f"'vpc_profile' must be null or a profile name matching {PATTERN} in the agent definition file"

TOOL_MAIN_PY = """
class Tool:
    def execute(self, context):
        return "ok"
"""

TEST_DEFINITION = """
test_cases:
  - name: Test Get Order
    input: "1"
    expected: "ok"
"""


def passive_definition(first_tool_lines="", agent_lines=""):
    """A passive agent with two tools. ``first_tool_lines`` go inside the first tool, ``agent_lines`` on the agent."""
    return f"""
agents:
  order_agent:
    name: Order Agent
    description: An agent that reads orders
    instructions:
      - Always answer politely and keep the answers short.
      - Ask for the order number before calling a tool.
      - Never invent order data that a tool did not return.
    guardrails:
      - Never share information about other customers or their orders.
{agent_lines}    tools:
      - get_order:
          name: Get Order
          description: Reads an order
          source:
            path: tools/get_order
            entrypoint: main.Tool
{first_tool_lines}      - get_weather:
          name: Get Weather
          description: Reads the weather
          source:
            path: tools/get_weather
            entrypoint: main.Tool
"""


def active_definition(rule_lines="", agent_lines="", pre_processing_lines=""):
    """An active agent with one rule. The extra lines go inside the rule, the agent and ``pre_processing``."""
    return f"""
agents:
  order_agent:
    name: Order Agent
    description: An active agent
    language: pt_BR
{agent_lines}{pre_processing_lines}    rules:
      first_rule:
        template: first_template
        display_name: First Rule
        start_condition: contact.name is not None
        source:
          entrypoint: main.FirstRule
          path: rules/first_rule
{rule_lines}        example: {{}}
"""


def write_passive_project(definition):
    """Write the definition and the two tool folders the packager reads, relative to the current directory."""
    import os

    with open("agents.yaml", "w") as f:
        f.write(definition)
    for tool in ("get_order", "get_weather"):
        os.makedirs(f"tools/{tool}", exist_ok=True)
        with open(f"tools/{tool}/main.py", "w") as f:
            f.write(TOOL_MAIN_PY)
        with open(f"tools/{tool}/requirements.txt", "w") as f:
            f.write("requests\n")
        with open(f"tools/{tool}/test_definition.yaml", "w") as f:
            f.write(TEST_DEFINITION)
    return "agents.yaml"


def write_definition_only(definition):
    with open("agents.yaml", "w") as f:
        f.write(definition)
    return "agents.yaml"


def sent_definition(request):
    """The ``definition`` field of the multipart request the CLI sent, parsed."""
    content_type = request.headers["Content-Type"].encode()
    message = BytesParser(policy=default).parsebytes(b"Content-Type: " + content_type + b"\r\n\r\n" + request.body)
    for part in message.iter_parts():
        if part.get_param("name", header="content-disposition") == "definition":
            return json.loads(part.get_payload(decode=True))
    raise AssertionError("the request has no 'definition' field")


def stream(*events):
    """A newline-separated JSON stream, as the CLI backend sends it."""
    return "".join(json.dumps(event) + "\n" for event in events)
