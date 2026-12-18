"""Shared helpers for the channel command-flow tests.

The flow tests stub only the HTTP boundary (``requests_mock``) and ``Store``. The real validator, handler and
``CLIClient`` run, and the real ``~/.weni_cli`` is never read or written.
"""

import re

from click.testing import CliRunner

from weni_cli.cli import cli
from weni_cli.store import STORE_CLI_BASE_URL, STORE_PROJECT_UUID_KEY, STORE_TOKEN_KEY, Store

PROJECT_UUID = "123e4567-e89b-12d3-a456-426614174000"
CHANNEL_UUID = "11111111-1111-4111-8111-111111111111"
BASE_URL = "https://cli.test.weni.example"
CHANNELS_URL = f"{BASE_URL}/api/v1/channels"
CHANNEL_URL = f"{CHANNELS_URL}/{CHANNEL_UUID}"

# Obviously fake values. None of them may appear in any error, warning or default `get` output.
FAKE_CLIENT_SECRET = "fake-client-secret"
FAKE_REFRESH_TOKEN = "fake-refresh-token"
FAKE_BODY_SECRET = "fake-body-secret"
FAKE_HEADER_SECRET = "fake-header-secret"
FAKE_URL_PASSWORD = "fake-url-password"
FAKE_SECRETS = (FAKE_CLIENT_SECRET, FAKE_REFRESH_TOKEN, FAKE_BODY_SECRET, FAKE_HEADER_SECRET, FAKE_URL_PASSWORD)

_PANEL_BORDER = re.compile(r"[│╭╮╰╯─]")


def install_store(mocker, **overrides):
    """Replace ``Store`` so nothing touches the real ``~/.weni_cli``. Returns the values it serves."""
    values = {
        STORE_TOKEN_KEY: "fake-login-token",
        STORE_PROJECT_UUID_KEY: PROJECT_UUID,
        STORE_CLI_BASE_URL: BASE_URL,
    }
    values.update(overrides)
    mocker.patch.object(Store, "__init__", return_value=None)
    mocker.patch.object(Store, "get", side_effect=lambda key, default=None: values.get(key, default))
    return values


def run_cli(*args):
    """Invoke the real ``weni`` command group."""
    return CliRunner().invoke(cli, [str(arg) for arg in args])


def panel_text(output):
    """Rich panels wrap long lines and draw borders. Drop the borders and collapse whitespace to compare text."""
    return " ".join(_PANEL_BORDER.sub(" ", output).split())


def write_file(tmp_path, content, name="definition.yaml"):
    path = tmp_path / name
    path.write_text(content)
    return path
