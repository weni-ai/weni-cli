import pytest

from tests.channel_flow_support import (
    CHANNELS_URL,
    PROJECT_UUID,
    install_store,
    panel_text,
    run_cli,
    write_file,
)
from weni_cli.store import STORE_PROJECT_UUID_KEY, STORE_TOKEN_KEY

DEFINITION = """
channels:
  - name: "Demo E2"
    channel_type: E2
    schemes: ["external"]
    config:
      send_url: https://partner.example.com/send
      send_method: POST
      send_template: "{}"
      content_type: application/json
      receive_template: "{}"
"""

CREATED = {"uuid": "22222222-2222-4222-8222-222222222222", "name": "Demo E2"}


@pytest.fixture
def store(mocker):
    return install_store(mocker)


def test_create_sends_the_first_channel_and_reports_success(requests_mock, store, tmp_path):
    requests_mock.post(CHANNELS_URL, json=CREATED)

    result = run_cli("channel", "create", write_file(tmp_path, DEFINITION))

    assert result.exit_code == 0
    assert requests_mock.call_count == 1
    request = requests_mock.last_request
    assert request.headers["X-Project-Uuid"] == PROJECT_UUID
    assert request.json() == {
        "project_uuid": PROJECT_UUID,
        "channel_definition": {
            "name": "Demo E2",
            "channel_type": "E2",
            "schemes": ["external"],
            "config": {
                "send_url": "https://partner.example.com/send",
                "send_method": "POST",
                "send_template": "{}",
                "content_type": "application/json",
                "receive_template": "{}",
            },
        },
    }
    text = panel_text(result.output)
    assert "Channel created successfully" in text
    assert "Name: Demo E2" in text
    assert f"UUID: {CREATED['uuid']}" in text


def test_create_with_a_refresh_validation_failure_exits_1_and_sends_nothing(requests_mock, store, tmp_path):
    definition = DEFINITION.replace(
        'receive_template: "{}"',
        'receive_template: "{}"\n      token_refresh_enabled: true\n      token_refresh_type: refresh',
    )

    result = run_cli("channel", "create", write_file(tmp_path, definition))

    assert result.exit_code == 1
    assert requests_mock.call_count == 0
    text = panel_text(result.output)
    assert "'config.token_refresh_config'" in text
    assert "Channel at index 0" in text
    assert "Channel created successfully" not in text


def test_create_without_a_selected_project_sends_nothing(requests_mock, mocker, tmp_path):
    install_store(mocker, **{STORE_PROJECT_UUID_KEY: None})

    result = run_cli("channel", "create", write_file(tmp_path, DEFINITION))

    assert result.exit_code == 0
    assert requests_mock.call_count == 0
    assert "No project selected, please select a project first" in panel_text(result.output)


def test_create_without_a_login_token_is_refused_by_the_api(requests_mock, mocker, tmp_path):
    install_store(mocker, **{STORE_TOKEN_KEY: None})
    requests_mock.post(CHANNELS_URL, status_code=401, json={"detail": "Invalid token"})

    result = run_cli("channel", "create", write_file(tmp_path, DEFINITION))

    assert result.exit_code == 0
    assert requests_mock.last_request.headers["Authorization"] == "Bearer None"
    assert "Error: Failed to create channel: Invalid authentication token" in result.output
    assert "Channel created successfully" not in result.output


@pytest.mark.parametrize("status_code", [401, 403, 500])
def test_create_reports_api_failures(requests_mock, store, tmp_path, status_code):
    requests_mock.post(CHANNELS_URL, status_code=status_code, json={"detail": "denied"})

    result = run_cli("channel", "create", write_file(tmp_path, DEFINITION))

    assert result.exit_code == 0
    assert "Error: Failed to create channel:" in result.output
    assert "Channel created successfully" not in result.output


def test_create_reports_an_empty_definition_file(requests_mock, store, tmp_path):
    result = run_cli("channel", "create", write_file(tmp_path, ""))

    assert result.exit_code == 0
    assert requests_mock.call_count == 0
    assert "Empty definition file" in panel_text(result.output)


def test_create_reports_a_definition_without_channels_as_before(requests_mock, store, tmp_path):
    result = run_cli("channel", "create", write_file(tmp_path, "something: else\n"))

    # The existing ValueError of CLIClient.create_channel is reported by cli.py, as before.
    assert result.exit_code == 0
    assert "Error: No channels found in definition" in result.output
    assert requests_mock.call_count == 0


def test_create_requires_an_existing_definition_file(requests_mock, store, tmp_path):
    result = run_cli("channel", "create", tmp_path / "missing.yaml")

    assert result.exit_code != 0
    assert requests_mock.call_count == 0
