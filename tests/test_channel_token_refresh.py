"""Command-flow tests for the E2 OAuth2 token refresh support in `weni channel create`, `update` and `get`.

Each flow goes through ``CliRunner`` against the real ``weni`` group, with ``requests_mock`` at the HTTP boundary.
"""

import json
import re
from pathlib import Path

import pytest
import yaml

from tests.channel_flow_support import (
    CHANNEL_URL,
    CHANNELS_URL,
    FAKE_BODY_SECRET,
    FAKE_CLIENT_SECRET,
    FAKE_HEADER_SECRET,
    FAKE_REFRESH_TOKEN,
    FAKE_SECRETS,
    FAKE_URL_PASSWORD,
    PROJECT_UUID,
    install_store,
    panel_text,
    run_cli,
    write_file,
)

CREATED = {"uuid": "22222222-2222-4222-8222-222222222222", "name": "Partner API"}


@pytest.fixture
def store(mocker):
    return install_store(mocker)


# ---------------------------------------------------------------------------------------------------------------
# create
# ---------------------------------------------------------------------------------------------------------------

E2_BASE = """
channels:
  - name: "Partner API"
    channel_type: E2
    schemes: ["external"]
    config:
      send_url: https://partner.example.com/send
      send_method: POST
      send_template: "{}"
      content_type: application/json
      receive_template: "{}"
      send_authorization: "Bearer fake-access-token"
"""

REFRESH_OBJECT_YAML = """      token_refresh_enabled: true
      token_refresh_type: refresh
      token_refresh_config:
        method: POST
        url: https://partner.example.com/oauth/token
        headers:
          Content-Type: application/x-www-form-urlencoded
        when:
          match: any
          status_codes: [401]
        token_field: access_token
        expires_in_field: expires_in
      refresh_token: "fake-refresh-token"
      expires_in: 1774132800
      client_id: "fake-client-id"
      client_secret: "fake-client-secret"
"""

REFRESH_OBJECT = {
    "method": "POST",
    "url": "https://partner.example.com/oauth/token",
    "headers": {"Content-Type": "application/x-www-form-urlencoded"},
    "when": {"match": "any", "status_codes": [401]},
    "token_field": "access_token",
    "expires_in_field": "expires_in",
}

CUSTOM_OBJECT = {
    "method": "POST",
    "url": "https://partner.example.com/oauth/token",
    "headers": {"Content-Type": "application/json"},
    "body": '{"grant_type":"client_credentials"}',
    "when": {"match": "any", "status_codes": [401, 403]},
    "token_field": "access_token",
}


def _compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _create(tmp_path, config_yaml):
    return run_cli("channel", "create", write_file(tmp_path, E2_BASE + config_yaml))


def _posted_config(requests_mock):
    posts = [request for request in requests_mock.request_history if request.method == "POST"]
    assert len(posts) == 1
    return posts[0].json()["channel_definition"]["config"]


def test_create_sends_the_refresh_object_as_compact_json_and_every_other_key_as_a_string(
    requests_mock, store, tmp_path
):
    """AC-01 and AC-03."""
    requests_mock.post(CHANNELS_URL, json=CREATED)

    result = _create(tmp_path, REFRESH_OBJECT_YAML)

    assert result.exit_code == 0
    assert "Channel created successfully" in result.output
    config = _posted_config(requests_mock)
    assert config["token_refresh_config"] == _compact(REFRESH_OBJECT)
    assert config["token_refresh_enabled"] == "true"
    assert config["token_refresh_type"] == "refresh"
    assert config["expires_in"] == "1774132800"
    assert config["refresh_token"] == FAKE_REFRESH_TOKEN
    assert config["client_secret"] == FAKE_CLIENT_SECRET
    # Other keys are untouched.
    assert config["send_url"] == "https://partner.example.com/send"
    assert config["send_authorization"] == "Bearer fake-access-token"
    assert "Warning" not in result.output


def test_create_accepts_a_custom_refresh_config_given_as_an_object(requests_mock, store, tmp_path):
    requests_mock.post(CHANNELS_URL, json=CREATED)
    custom_yaml = (
        "      token_refresh_enabled: 'yes'\n"
        "      token_refresh_type: custom\n"
        "      token_refresh_config:\n"
        "        method: POST\n"
        "        url: https://partner.example.com/oauth/token\n"
        "        headers:\n"
        "          Content-Type: application/json\n"
        '        body: \'{"grant_type":"client_credentials"}\'\n'
        "        when:\n"
        "          match: any\n"
        "          status_codes: [401, 403]\n"
        "        token_field: access_token\n"
    )

    result = _create(tmp_path, custom_yaml)

    assert result.exit_code == 0
    config = _posted_config(requests_mock)
    assert config["token_refresh_config"] == _compact(CUSTOM_OBJECT)
    assert config["token_refresh_enabled"] == "yes"


@pytest.mark.parametrize(
    "keys, expected",
    [
        ("refresh", REFRESH_OBJECT),
        ("custom", CUSTOM_OBJECT),
    ],
)
def test_create_gives_the_same_compact_json_for_an_object_and_a_json_string(
    requests_mock, store, tmp_path, keys, expected
):
    requests_mock.post(CHANNELS_URL, json=CREATED)
    as_string = yaml.safe_dump(json.dumps(expected, indent=2))
    as_object = yaml.safe_dump(expected, sort_keys=False)  # key order is kept in the compact JSON

    def _definition(config_yaml):
        indented = "".join(f"        {line}\n" for line in config_yaml.splitlines())
        head = (
            "      token_refresh_enabled: true\n"
            f"      token_refresh_type: {keys}\n"
            "      refresh_token: fake-refresh-token\n"
        )
        return head, indented

    head, indented = _definition(as_object)
    object_result = _create(tmp_path, head + "      token_refresh_config:\n" + indented)
    object_config = _posted_config(requests_mock)
    requests_mock.reset_mock()

    head, _ = _definition(as_string)
    string_result = _create(tmp_path, head + f"      token_refresh_config: {as_string}")
    string_config = _posted_config(requests_mock)

    assert object_result.exit_code == 0 and string_result.exit_code == 0
    assert object_config["token_refresh_config"] == string_config["token_refresh_config"] == _compact(expected)


def test_create_converts_a_yaml_boolean_and_number_to_strings(requests_mock, store, tmp_path):
    """AC-03: `token_refresh_enabled: true` and `expires_in: 1774132800` arrive as strings."""
    requests_mock.post(CHANNELS_URL, json=CREATED)

    result = _create(tmp_path, REFRESH_OBJECT_YAML)

    assert result.exit_code == 0
    config = _posted_config(requests_mock)
    assert config["token_refresh_enabled"] == "true"
    assert config["expires_in"] == "1774132800"
    for key in ("token_refresh_enabled", "token_refresh_type", "token_refresh_config", "refresh_token", "expires_in"):
        assert isinstance(config[key], str)


def test_create_converts_integer_enabled_values(requests_mock, store, tmp_path):
    requests_mock.post(CHANNELS_URL, json=CREATED)

    result = _create(tmp_path, REFRESH_OBJECT_YAML.replace("token_refresh_enabled: true", "token_refresh_enabled: 1"))

    assert result.exit_code == 0
    assert _posted_config(requests_mock)["token_refresh_enabled"] == "1"


def test_create_without_activating_keys_sends_the_loaded_mapping_untouched(requests_mock, store, tmp_path):
    """AC-06: a definition without the activating keys (even with `client_id: 123`) is not rewritten."""
    requests_mock.post(CHANNELS_URL, json=CREATED)
    definition = E2_BASE + "      client_id: 123\n      expires_in: 3600\n      refresh_token: 007\n"

    result = run_cli("channel", "create", write_file(tmp_path, definition))

    assert result.exit_code == 0
    expected = yaml.safe_load(definition)["channels"][0]
    sent = requests_mock.last_request.json()["channel_definition"]
    assert sent == expected
    assert sent["config"]["client_id"] == 123
    assert sent["config"]["expires_in"] == 3600
    assert sent["config"]["refresh_token"] == 7
    assert "Warning" not in result.output


def test_create_leaves_a_non_e2_definition_with_refresh_keys_untouched(requests_mock, store, tmp_path):
    """AC-06: only E2 channels are inspected."""
    requests_mock.post(CHANNELS_URL, json=CREATED)
    definition = (
        E2_BASE.replace("channel_type: E2", "channel_type: WAC")
        + "      token_refresh_enabled: true\n      token_refresh_type: bogus\n      expires_in: 3600\n"
    )

    result = run_cli("channel", "create", write_file(tmp_path, definition))

    assert result.exit_code == 0
    assert requests_mock.last_request.json()["channel_definition"] == yaml.safe_load(definition)["channels"][0]


def test_create_validates_only_the_first_channel(requests_mock, store, tmp_path):
    requests_mock.post(CHANNELS_URL, json=CREATED)
    second = (
        '  - name: "Second"\n    channel_type: E2\n    schemes: ["external"]\n'
        "    config:\n      token_refresh_enabled: true\n      token_refresh_type: bogus\n"
    )

    result = run_cli("channel", "create", write_file(tmp_path, E2_BASE + REFRESH_OBJECT_YAML + second))

    assert result.exit_code == 0
    assert requests_mock.call_count == 1


def test_create_with_all_four_warnings_still_posts_and_shows_one_warning_panel(requests_mock, store, tmp_path):
    """AC-07: warnings never block."""
    requests_mock.post(CHANNELS_URL, json=CREATED)
    definition = (
        E2_BASE.replace('send_authorization: "Bearer fake-access-token"', 'send_authorization: "Basic xyz"')
        + "      token_refresh_enabled: true\n"
        + "      token_refresh_type: refresh\n"
        + "      token_refresh_config:\n"
        + "        url: https://partner.example.com/oauth/token\n"
        + "        when:\n"
        + "          match: any\n"
        + "          status_codes: [401, 500]\n"
        + "          expired: true\n"
        + "      refresh_token: fake-refresh-token\n"
        + "      expires_in: 3600\n"
    )

    result = run_cli("channel", "create", write_file(tmp_path, definition))

    assert result.exit_code == 0
    assert requests_mock.call_count == 1
    assert result.output.count("Warning") == 1
    text = panel_text(result.output)
    assert text.count("- ") == 4
    assert "send_authorization" in text
    assert "when.expired" in text
    assert "when.status_codes" in text and "500" in text
    assert "expires_in' (3600)" in text
    assert text.index("Warning") < text.index("Channel created successfully")
    config = _posted_config(requests_mock)
    assert config["send_authorization"] == "Basic xyz"
    assert config["expires_in"] == "3600"


@pytest.mark.parametrize(
    "replacements, field",
    [
        ({"token_refresh_type: refresh": "token_refresh_type: oauth"}, "config.token_refresh_type"),
        ({'      refresh_token: "fake-refresh-token"\n': ""}, "config.refresh_token"),
        (
            {"url: https://partner.example.com/oauth/token": "url: ftp://partner.example.com/oauth/token"},
            "config.token_refresh_config.url",
        ),
        ({"expires_in: 1774132800": "expires_in: 3600.5"}, "config.expires_in"),
        # Quoted: an unquoted `on` is a YAML 1.1 boolean, which the CLI converts to "true".
        ({"token_refresh_enabled: true": "token_refresh_enabled: 'on'"}, "config.token_refresh_enabled"),
        ({"match: any": "match: all"}, "config.token_refresh_config.when.match"),
        ({"status_codes: [401]": "status_codes: ['401']"}, "config.token_refresh_config.when.status_codes"),
        ({'client_id: "fake-client-id"': "client_id: 123"}, "config.client_id"),
    ],
)
def test_create_rejects_an_invalid_refresh_config_before_any_request(
    requests_mock, store, tmp_path, replacements, field
):
    """AC-02: the error names the field, the exit code is 1 and no POST is sent."""
    config_yaml = REFRESH_OBJECT_YAML
    for old, new in replacements.items():
        assert old in config_yaml
        config_yaml = config_yaml.replace(old, new)

    result = _create(tmp_path, config_yaml)

    assert result.exit_code == 1
    assert requests_mock.call_count == 0
    text = panel_text(result.output)
    assert f"'{field}'" in text
    assert "Channel at index 0" in text
    assert "in the channel definition file" in text
    assert "Channel created successfully" not in text


def test_create_rejects_a_custom_config_without_a_body(requests_mock, store, tmp_path):
    config_yaml = (
        "      token_refresh_enabled: true\n"
        "      token_refresh_type: custom\n"
        "      token_refresh_config:\n"
        "        url: https://partner.example.com/oauth/token\n"
    )

    result = _create(tmp_path, config_yaml)

    assert result.exit_code == 1
    assert requests_mock.call_count == 0
    assert "'config.token_refresh_config.body'" in panel_text(result.output)


def test_create_never_prints_a_secret(requests_mock, store, tmp_path):
    """AC-08: no create output carries a fixture secret, on a failure, with warnings or on success."""
    requests_mock.post(CHANNELS_URL, json=CREATED)
    secret_config = (
        "      token_refresh_enabled: true\n"
        "      token_refresh_type: custom\n"
        "      token_refresh_config:\n"
        f"        url: https://user:{FAKE_URL_PASSWORD}@partner.example.com/oauth/token?secret={FAKE_URL_PASSWORD}\n"
        "        headers:\n"
        f"          Authorization: {FAKE_HEADER_SECRET}\n"
        f"        body: {FAKE_BODY_SECRET}\n"
        "        when:\n"
        "          match: any\n"
        "          status_codes: [401, 500]\n"
        f"      refresh_token: {FAKE_REFRESH_TOKEN}\n"
        f"      client_secret: {FAKE_CLIENT_SECRET}\n"
        "      expires_in: 3600\n"
    )
    failing = secret_config.replace("url: https://user", "url: ftp://user")
    wrong_type = secret_config.replace(f"client_secret: {FAKE_CLIENT_SECRET}", "client_secret: 123")

    outputs = [
        _create(tmp_path, secret_config).output,  # success with warnings
        _create(tmp_path, failing).output,  # layer 2 error
        _create(tmp_path, wrong_type).output,  # layer 1 error
    ]

    assert "Channel created successfully" in outputs[0]
    assert "Warning" in outputs[0]
    assert "Error" in outputs[1] and "Error" in outputs[2]
    for output in outputs:
        for secret in FAKE_SECRETS:
            assert secret not in output
        assert "fake-access-token" not in output


def test_create_posts_to_the_project_bound_endpoint(requests_mock, store, tmp_path):
    requests_mock.post(CHANNELS_URL, json=CREATED)

    _create(tmp_path, REFRESH_OBJECT_YAML)

    assert requests_mock.last_request.json()["project_uuid"] == PROJECT_UUID
    assert requests_mock.last_request.url == CHANNELS_URL
    assert CHANNEL_URL not in requests_mock.last_request.url


# ---------------------------------------------------------------------------------------------------------------
# update
# ---------------------------------------------------------------------------------------------------------------

STORED_REFRESH_CONFIG = {
    "send_url": "https://partner.example.com/send",
    "send_authorization": "Bearer stored-access-token",
    "token_refresh_enabled": "true",
    "token_refresh_type": "refresh",
    "token_refresh_config": _compact(REFRESH_OBJECT),
    "refresh_token": FAKE_REFRESH_TOKEN,
    "expires_in": "1774132800",
    "client_secret": FAKE_CLIENT_SECRET,
}


def _stored_channel(config, channel_type="E2"):
    return {
        "uuid": "11111111-1111-4111-8111-111111111111",
        "name": "Partner API",
        "channel_type": channel_type,
        "address": "partner",
        "is_active": True,
        "org": PROJECT_UUID,
        "config": config,
    }


def _stub_channel(requests_mock, config, channel_type="E2"):
    requests_mock.get(CHANNEL_URL, json=_stored_channel(config, channel_type))
    requests_mock.patch(CHANNEL_URL, json={"uuid": "11111111-1111-4111-8111-111111111111", "name": "Partner API"})


def _update(tmp_path, file_content, *extra_args):
    config_file = write_file(tmp_path, file_content, name="config.yaml")
    return run_cli(
        "channel", "update", "11111111-1111-4111-8111-111111111111", "--config-file", config_file, *extra_args
    )


def _methods(requests_mock):
    return [request.method for request in requests_mock.request_history]


def _patched_body(requests_mock):
    patches = [request for request in requests_mock.request_history if request.method == "PATCH"]
    assert len(patches) == 1
    return patches[0].json()


def test_update_that_only_enables_refresh_on_a_channel_with_a_valid_stored_config_passes(
    requests_mock, store, tmp_path
):
    """AC-04 (a)."""
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)

    result = _update(tmp_path, 'token_refresh_enabled: "true"\n')

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    assert _patched_body(requests_mock) == {"config": {"token_refresh_enabled": "true"}}
    assert "Channel updated successfully" in result.output
    assert "Warning" not in result.output


def test_update_fails_when_the_stored_config_has_no_url(requests_mock, store, tmp_path):
    """AC-04 (b): the stored config is part of the validation."""
    stored = {"token_refresh_config": '{"when":{"match":"any"}}', "refresh_token": FAKE_REFRESH_TOKEN}
    _stub_channel(requests_mock, stored)

    result = _update(tmp_path, "token_refresh_enabled: true\ntoken_refresh_type: refresh\n")

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    text = panel_text(result.output)
    assert "'config.token_refresh_config.url'" in text
    assert "in the config after merging with the stored channel config" in text
    assert "Channel updated successfully" not in text


def test_update_fails_when_switching_to_refresh_with_an_empty_stored_refresh_token(requests_mock, store, tmp_path):
    """AC-04 (c)."""
    stored = {
        **STORED_REFRESH_CONFIG,
        "token_refresh_type": "custom",
        "token_refresh_config": _compact(CUSTOM_OBJECT),
        "refresh_token": "",
    }
    _stub_channel(requests_mock, stored)

    result = _update(tmp_path, "token_refresh_type: refresh\n")

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    assert "'config.refresh_token'" in panel_text(result.output)


def test_update_sends_only_the_files_keys_and_warns_about_overwriting_courier_state(requests_mock, store, tmp_path):
    """AC-04 (d) and AC-07: the PATCH is the file's keys, never the merged config."""
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)

    result = _update(tmp_path, 'send_authorization: "Bearer new-access-token"\n', "--name", "Renamed")

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    assert _patched_body(requests_mock) == {
        "name": "Renamed",
        "config": {"send_authorization": "Bearer new-access-token"},
    }
    text = panel_text(result.output)
    assert result.output.count("Warning") == 1
    assert "'send_authorization'" in text
    assert "Courier rewrites" in text
    assert text.index("Warning") < text.index("Channel updated successfully")


def test_update_warns_for_every_courier_maintained_key_in_the_file(requests_mock, store, tmp_path):
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)

    result = _update(tmp_path, 'refresh_token: "fake-new-refresh-token"\nexpires_in: 1774139999\nclient_id: "cid"\n')

    assert result.exit_code == 0
    assert _patched_body(requests_mock) == {
        "config": {"refresh_token": "fake-new-refresh-token", "expires_in": "1774139999", "client_id": "cid"}
    }
    text = panel_text(result.output)
    assert "'refresh_token', 'expires_in'" in text
    assert "client_id" not in text


def test_update_does_not_warn_about_overwriting_when_the_file_enables_refresh_on_a_disabled_channel(
    requests_mock, store, tmp_path
):
    """AC-04 (e): seeding the initial state while enabling is not an overwrite."""
    stored = {**STORED_REFRESH_CONFIG, "token_refresh_enabled": "false"}
    _stub_channel(requests_mock, stored)

    result = _update(tmp_path, 'token_refresh_enabled: true\nsend_authorization: "Bearer seed-token"\n')

    assert result.exit_code == 0
    assert _patched_body(requests_mock) == {
        "config": {"token_refresh_enabled": "true", "send_authorization": "Bearer seed-token"}
    }
    assert "Warning" not in result.output
    assert "Courier rewrites" not in panel_text(result.output)


def test_update_that_disables_refresh_skips_the_layer_2_checks(requests_mock, store, tmp_path):
    """AC-04 (f): a broken stored refresh config does not block turning the feature off."""
    stored = {"token_refresh_enabled": "true", "token_refresh_type": "nonsense", "token_refresh_config": "not json"}
    _stub_channel(requests_mock, stored)

    result = _update(tmp_path, "token_refresh_enabled: false\n")

    assert result.exit_code == 0
    assert _patched_body(requests_mock) == {"config": {"token_refresh_enabled": "false"}}
    assert "Warning" not in result.output


@pytest.mark.parametrize("status_code", [401, 403, 404, 500])
def test_update_stops_when_the_get_fails(requests_mock, store, tmp_path, status_code):
    """AC-04 (g)."""
    requests_mock.get(CHANNEL_URL, status_code=status_code, json={"detail": "nope"})
    requests_mock.patch(CHANNEL_URL, json={})

    result = _update(tmp_path, 'send_authorization: "Bearer x"\n')

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    assert "Failed to get channel:" in panel_text(result.output) or "Invalid authentication token" in panel_text(
        result.output
    )
    assert "Channel updated successfully" not in result.output


def test_update_treats_a_stored_config_that_is_not_a_mapping_as_empty(requests_mock, store, tmp_path):
    stored_channel = _stored_channel("garbage")
    requests_mock.get(CHANNEL_URL, json=stored_channel)
    requests_mock.patch(CHANNEL_URL, json={})
    complete = (
        "token_refresh_enabled: true\n"
        "token_refresh_type: refresh\n"
        f"token_refresh_config: '{_compact(REFRESH_OBJECT)}'\n"
        "refresh_token: fake-refresh-token\n"
    )

    ok = _update(tmp_path, complete)
    assert ok.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    requests_mock.reset_mock()

    incomplete = _update(tmp_path, "token_refresh_enabled: true\n")
    assert incomplete.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    assert "'config.token_refresh_type'" in panel_text(incomplete.output)


def test_update_reads_an_unparsable_stored_refresh_config_as_invalid_when_enabled(requests_mock, store, tmp_path):
    stored = {**STORED_REFRESH_CONFIG, "token_refresh_config": "not json"}
    _stub_channel(requests_mock, stored)

    result = _update(tmp_path, 'send_authorization: "Bearer x"\n')

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    assert "'config.token_refresh_config'" in panel_text(result.output)


def test_update_normalizes_the_files_keys_in_the_patch(requests_mock, store, tmp_path):
    stored = {**STORED_REFRESH_CONFIG, "token_refresh_enabled": "false"}
    _stub_channel(requests_mock, stored)

    result = _update(
        tmp_path, "token_refresh_enabled: true\nexpires_in: 1774140000\nsend_url: https://new.example.com\n"
    )

    assert result.exit_code == 0
    assert _patched_body(requests_mock) == {
        "config": {"token_refresh_enabled": "true", "expires_in": "1774140000", "send_url": "https://new.example.com"}
    }


def test_update_replaces_token_refresh_config_as_a_whole_compact_string(requests_mock, store, tmp_path):
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)
    new_config = {**REFRESH_OBJECT, "url": "https://partner.example.com/v2/token"}

    # The config file may be JSON; the refresh config is given as an object and replaces the stored string.
    result = _update(tmp_path, json.dumps({"token_refresh_config": new_config}, indent=2))

    assert result.exit_code == 0
    assert _patched_body(requests_mock) == {"config": {"token_refresh_config": _compact(new_config)}}


def test_update_rejects_a_file_key_with_the_wrong_type_before_any_patch(requests_mock, store, tmp_path):
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)

    result = _update(tmp_path, "client_id: 123\n")

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    text = panel_text(result.output)
    assert "'config.client_id'" in text
    assert "in the config file" in text


def test_update_rejects_an_invalid_file_value_even_when_the_channel_is_not_enabled(requests_mock, store, tmp_path):
    _stub_channel(requests_mock, {"send_url": "https://partner.example.com/send"})

    result = _update(tmp_path, "token_refresh_enabled: 'on'\n")

    assert result.exit_code == 1
    assert _methods(requests_mock) == ["GET"]
    assert "'config.token_refresh_enabled'" in panel_text(result.output)


def test_update_without_refresh_keys_makes_no_get(requests_mock, store, tmp_path):
    """AC-06."""
    requests_mock.patch(CHANNEL_URL, json={})

    result = _update(tmp_path, "send_url: https://new.example.com\nport: 8080\n")

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["PATCH"]
    assert _patched_body(requests_mock) == {"config": {"send_url": "https://new.example.com", "port": 8080}}


def test_update_of_a_non_e2_channel_sends_the_file_as_written(requests_mock, store, tmp_path):
    """AC-06: a WAC channel with refresh keys is not validated and nothing is rewritten."""
    _stub_channel(requests_mock, {}, channel_type="WAC")

    result = _update(tmp_path, "token_refresh_enabled: true\ntoken_refresh_type: bogus\nexpires_in: 3600\n")

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    assert _patched_body(requests_mock) == {
        "config": {"token_refresh_enabled": True, "token_refresh_type": "bogus", "expires_in": 3600}
    }
    assert "Warning" not in result.output


def test_update_on_an_e2_channel_without_refresh_configured_sends_the_file_as_written(requests_mock, store, tmp_path):
    """A refresh-related file key that does not configure the feature (merged config has no activating key)."""
    _stub_channel(requests_mock, {"send_url": "https://partner.example.com/send"})

    result = _update(tmp_path, 'send_authorization: "Basic xyz"\nexpires_in: 3600\n')

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    assert _patched_body(requests_mock) == {"config": {"send_authorization": "Basic xyz", "expires_in": 3600}}
    assert "Warning" not in result.output


def test_update_warns_about_the_merged_config_without_blocking(requests_mock, store, tmp_path):
    """AC-07 on update: the shared warnings are computed on the merged config."""
    _stub_channel(requests_mock, STORED_REFRESH_CONFIG)

    result = _update(tmp_path, 'send_authorization: "Basic xyz"\nexpires_in: 3600\n')

    assert result.exit_code == 0
    assert _methods(requests_mock) == ["GET", "PATCH"]
    text = panel_text(result.output)
    assert result.output.count("Warning") == 1
    assert "does not start with 'Bearer '" in text
    assert "expires_in' (3600)" in text
    assert "Courier rewrites" in text


def test_update_without_a_selected_project_makes_no_request(requests_mock, mocker, tmp_path):
    install_store(mocker, project_uuid=None)

    result = _update(tmp_path, 'send_authorization: "Bearer x"\n')

    assert result.exit_code == 0
    assert requests_mock.call_count == 0
    assert "No project selected" in panel_text(result.output)


def test_update_never_prints_a_secret(requests_mock, store, tmp_path):
    """AC-08: stored secrets and file secrets stay out of errors and warnings."""
    stored = {
        **STORED_REFRESH_CONFIG,
        "token_refresh_config": _compact(
            {
                **CUSTOM_OBJECT,
                "url": f"https://user:{FAKE_URL_PASSWORD}@partner.example.com/oauth/token?secret={FAKE_URL_PASSWORD}",
                "headers": {"Authorization": FAKE_HEADER_SECRET},
                "body": FAKE_BODY_SECRET,
            }
        ),
        "token_refresh_type": "custom",
    }
    _stub_channel(requests_mock, stored)

    warning_run = _update(tmp_path, f'send_authorization: "Basic {FAKE_CLIENT_SECRET}"\nexpires_in: 3600\n')
    requests_mock.reset_mock()
    layer_1_run = _update(tmp_path, f"client_secret: 12345\nrefresh_token: {FAKE_REFRESH_TOKEN}\n")
    requests_mock.reset_mock()
    layer_2_run = _update(tmp_path, f'expires_in: "{FAKE_REFRESH_TOKEN}"\n')

    assert warning_run.exit_code == 0 and "Warning" in warning_run.output
    assert layer_1_run.exit_code == 1 and layer_2_run.exit_code == 1
    for output in (warning_run.output, layer_1_run.output, layer_2_run.output):
        for secret in FAKE_SECRETS:
            assert secret not in output
        assert "12345" not in output


# ---------------------------------------------------------------------------------------------------------------
# get
# ---------------------------------------------------------------------------------------------------------------

GET_REFRESH_OBJECT = {
    "method": "POST",
    "url": f"https://user:{FAKE_URL_PASSWORD}@partner.example.com/oauth/token?client=abc&secret={FAKE_URL_PASSWORD}",
    "headers": {"Authorization": FAKE_HEADER_SECRET, "Content-Type": "application/json"},
    "body": FAKE_BODY_SECRET,
    "when": {"match": "any", "status_codes": [401], "expired": True},
    "token_field": "access_token",
    "refresh_token_field": "refresh_token",
    "expires_in_field": "expires_in",
    "expires_in_default": 7200,
}

GET_STORED_CONFIG = {
    "send_url": "https://partner.example.com/send",
    "send_authorization": "Bearer fake-access-token",
    "token_refresh_enabled": "true",
    "token_refresh_type": "custom",
    "token_refresh_config": _compact(GET_REFRESH_OBJECT),
    "refresh_token": FAKE_REFRESH_TOKEN,
    "expires_in": "1774132800",
    "client_id": "visible-client-id",
    "client_secret": FAKE_CLIENT_SECRET,
}


def _get(requests_mock, config, *extra_args, channel_type="E2"):
    requests_mock.get(CHANNEL_URL, json=_stored_channel(config, channel_type))
    return run_cli("channel", "get", "11111111-1111-4111-8111-111111111111", *extra_args)


def _rendered_config(output):
    """The JSON object printed after `Config:` inside the panel.

    The panel folds long lines at its width. Dropping the borders and joining the lines without a separator restores
    the JSON, because whitespace between JSON tokens is optional and the folded values here contain no spaces.
    """
    text = "".join(line.strip("│ ") for line in output.splitlines())
    start = text.index("Config:") + len("Config:")
    return json.JSONDecoder().raw_decode(text[start:].strip())[0]


def test_get_masks_secrets_by_default_and_shows_the_e2_refresh_keys(requests_mock, store):
    """AC-05."""
    result = _get(requests_mock, GET_STORED_CONFIG)

    assert result.exit_code == 0
    config = _rendered_config(result.output)
    assert config["send_authorization"] == "****"
    assert config["refresh_token"] == "****"
    assert config["client_secret"] == "****"
    assert config["token_refresh_enabled"] == "true"
    assert config["token_refresh_type"] == "custom"
    assert config["expires_in"] == "1774132800"
    assert config["client_id"] == "visible-client-id"
    assert config["send_url"] == "https://partner.example.com/send"

    refresh = config["token_refresh_config"]
    assert isinstance(refresh, dict)
    assert refresh["body"] == "****"
    assert refresh["headers"] == {"Authorization": "****", "Content-Type": "****"}
    assert refresh["url"] == "https://****@partner.example.com/oauth/token?client=****&secret=****"
    assert refresh["method"] == "POST"
    assert refresh["when"] == {"match": "any", "status_codes": [401], "expired": True}
    assert refresh["token_field"] == "access_token"
    assert refresh["refresh_token_field"] == "refresh_token"
    assert refresh["expires_in_field"] == "expires_in"
    assert refresh["expires_in_default"] == 7200


def test_get_never_prints_a_secret_by_default(requests_mock, store):
    """AC-08."""
    result = _get(requests_mock, GET_STORED_CONFIG)

    assert result.exit_code == 0
    for secret in FAKE_SECRETS:
        assert secret not in result.output
    assert "fake-access-token" not in result.output
    assert "client=abc" not in result.output  # query-parameter values are masked, names stay


def test_get_with_show_secrets_shows_everything_with_a_nested_refresh_object(requests_mock, store):
    result = _get(requests_mock, GET_STORED_CONFIG, "--show-secrets")

    assert result.exit_code == 0
    config = _rendered_config(result.output)
    assert config["send_authorization"] == "Bearer fake-access-token"
    assert config["refresh_token"] == FAKE_REFRESH_TOKEN
    assert config["client_secret"] == FAKE_CLIENT_SECRET
    assert config["token_refresh_enabled"] == "true"
    assert config["token_refresh_config"] == GET_REFRESH_OBJECT
    assert "****" not in result.output


@pytest.mark.parametrize("value", ["not json", "[1, 2]", '{"url": NaN}', 42])
def test_get_renders_an_unparsable_refresh_config_masked_by_default_and_raw_with_show_secrets(
    requests_mock, store, value
):
    config = {**GET_STORED_CONFIG, "token_refresh_config": value}

    default = _get(requests_mock, config)
    shown = _get(requests_mock, config, "--show-secrets")

    assert _rendered_config(default.output)["token_refresh_config"] == "****"
    assert _rendered_config(shown.output)["token_refresh_config"] == value


def test_get_on_an_e2_channel_without_refresh_keys_only_changes_send_authorization(requests_mock, store):
    config = {"send_url": "https://partner.example.com/send", "send_authorization": "Bearer abc", "api_key": "k"}

    result = _get(requests_mock, config)

    assert _rendered_config(result.output) == {
        "send_url": "https://partner.example.com/send",
        "send_authorization": "****",
        "api_key": "****",
    }


def test_get_on_a_non_e2_channel_keeps_masking_the_refresh_keys(requests_mock, store):
    """AC-06."""
    result = _get(requests_mock, GET_STORED_CONFIG, channel_type="WAC")

    config = _rendered_config(result.output)
    assert config["token_refresh_enabled"] == "****"
    assert config["token_refresh_type"] == "****"
    assert config["token_refresh_config"] == "****"
    assert config["send_authorization"] == "****"
    assert config["client_id"] == "visible-client-id"


def test_get_treats_a_config_that_is_not_a_mapping_as_before(requests_mock, store):
    result = _get(requests_mock, "garbage")

    assert result.exit_code == 0
    assert '"garbage"' in result.output


def test_get_without_a_selected_project_makes_no_request(requests_mock, mocker):
    install_store(mocker, project_uuid=None)

    result = run_cli("channel", "get", "11111111-1111-4111-8111-111111111111")

    assert result.exit_code == 0
    assert requests_mock.call_count == 0
    assert "No project selected" in panel_text(result.output)


@pytest.mark.parametrize("status_code", [401, 403, 404])
def test_get_reports_api_refusals(requests_mock, store, status_code):
    requests_mock.get(CHANNEL_URL, status_code=status_code, json={"detail": "refused"})

    result = run_cli("channel", "get", "11111111-1111-4111-8111-111111111111")

    assert result.exit_code == 0
    assert "Error: Failed to get channel:" in result.output
    assert "Config:" not in result.output


def test_get_without_a_login_token_is_refused_by_the_api(requests_mock, mocker):
    install_store(mocker, token=None)
    requests_mock.get(CHANNEL_URL, status_code=401, json={"detail": "Invalid token"})

    result = run_cli("channel", "get", "11111111-1111-4111-8111-111111111111")

    assert result.exit_code == 0
    assert "Invalid authentication token" in result.output
    assert "Config:" not in result.output


# ---------------------------------------------------------------------------------------------------------------
# release consistency (AC-09)
# ---------------------------------------------------------------------------------------------------------------

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent


def _pyproject_version():
    match = re.search(r'^version = "([^"]+)"', (REPOSITORY_ROOT / "pyproject.toml").read_text(), re.MULTILINE)
    assert match
    return match.group(1)


def _top_changelog_version():
    match = re.search(r"^## \[([^\]]+)\]", (REPOSITORY_ROOT / "CHANGELOG.md").read_text(), re.MULTILINE)
    assert match
    return match.group(1)


def test_pyproject_version_matches_the_top_changelog_heading():
    assert _pyproject_version() == _top_changelog_version() == "3.11.0"


def test_commands_glossary_lists_channel_get_and_update():
    glossary = (REPOSITORY_ROOT / "docs" / "utils" / "commands-glossary.md").read_text()

    assert "weni channel get" in glossary
    assert "weni channel update" in glossary
