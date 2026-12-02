import json

import pytest

from weni_cli.validators.channel_token_refresh import (
    MASKED_VALUE,
    UPDATE_FILE_ERROR_FORMAT,
    UPDATE_MERGED_ERROR_FORMAT,
    collect_warnings,
    create_error_format,
    has_refresh_related_key,
    is_configured,
    is_enabled,
    mask_token_refresh_config,
    normalize_refresh_keys,
    overwrite_warning,
    validate_effective_config,
)

CREATE_FORMAT = create_error_format(0)

# Obviously fake values. They must never appear in any message.
FAKE_CLIENT_SECRET = "fake-client-secret"
FAKE_REFRESH_TOKEN = "fake-refresh-token"
FAKE_BODY_SECRET = "fake-body-secret"
FAKE_HEADER_SECRET = "fake-header-secret"
FAKE_URL_PASSWORD = "fake-url-password"
FAKE_SECRETS = (FAKE_CLIENT_SECRET, FAKE_REFRESH_TOKEN, FAKE_BODY_SECRET, FAKE_HEADER_SECRET, FAKE_URL_PASSWORD)


def _refresh_object(**overrides):
    parsed = {
        "url": "https://partner.example.com/oauth/token",
        "when": {"match": "any", "status_codes": [401]},
        "token_field": "access_token",
    }
    parsed.update(overrides)
    return parsed


def _compact(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _valid_refresh_config(**overrides):
    """A normalized, enabled `refresh` config that passes both layers with no warning."""
    config = {
        "send_authorization": "Bearer fake-access-token",
        "token_refresh_enabled": "true",
        "token_refresh_type": "refresh",
        "token_refresh_config": _compact(_refresh_object()),
        "refresh_token": FAKE_REFRESH_TOKEN,
        "expires_in": "1774132800",
    }
    config.update(overrides)
    return config


def _normalize(config, error_format=CREATE_FORMAT):
    return normalize_refresh_keys(config, error_format)


def _error_for(config, error_format=CREATE_FORMAT):
    normalized, error = _normalize(config, error_format)
    assert normalized is None
    assert error
    return error


# ---------------------------------------------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("key", ["token_refresh_enabled", "token_refresh_type", "token_refresh_config"])
def test_activating_key_makes_a_config_configured(key):
    assert is_configured({key: "x"})


@pytest.mark.parametrize("key", ["refresh_token", "expires_in", "client_id", "client_secret", "send_authorization"])
def test_generic_keys_never_configure_on_their_own(key):
    assert not is_configured({key: "x"})


@pytest.mark.parametrize("value", ["true", "TRUE", " True ", "1", "yes", " YES"])
def test_enabled_values(value):
    assert is_enabled({"token_refresh_enabled": value})


@pytest.mark.parametrize("value", ["false", "0", "no", "on", "", "enabled", True, 1, None])
def test_not_enabled_values(value):
    # A non-string stored value counts as absent, as in Courier.
    assert not is_enabled({"token_refresh_enabled": value})


def test_enabled_is_false_when_the_key_is_missing():
    assert not is_enabled({})


@pytest.mark.parametrize(
    "key",
    [
        "token_refresh_enabled",
        "token_refresh_type",
        "token_refresh_config",
        "refresh_token",
        "expires_in",
        "client_id",
        "client_secret",
        "send_authorization",
    ],
)
def test_refresh_related_keys(key):
    assert has_refresh_related_key({key: "x"})


def test_unrelated_keys_are_not_refresh_related():
    assert not has_refresh_related_key({"send_url": "https://example.com", "content_type": "application/json"})


# ---------------------------------------------------------------------------------------------------------------
# Layer 1: token_refresh_enabled
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (True, "true"),
        (False, "false"),
        (1, "1"),
        (0, "0"),
        ("yes", "yes"),
        ("no", "no"),
        ("True", "True"),
        (" 0 ", " 0 "),
    ],
)
def test_token_refresh_enabled_is_normalized_to_a_string(value, expected):
    normalized, error = _normalize({"token_refresh_enabled": value})

    assert error is None
    assert normalized == {"token_refresh_enabled": expected}


@pytest.mark.parametrize("value", ["on", "enabled", "", 2, -1, 1.0, None, [], {}])
def test_token_refresh_enabled_rejects_other_values(value):
    error = _error_for({"token_refresh_enabled": value})

    assert "'config.token_refresh_enabled'" in error


def test_normalization_keeps_unrelated_keys_as_written():
    config = {"token_refresh_enabled": True, "send_url": "https://example.com", "port": 8080}

    normalized, error = _normalize(config)

    assert error is None
    assert normalized == {"token_refresh_enabled": "true", "send_url": "https://example.com", "port": 8080}
    assert config["token_refresh_enabled"] is True  # input is not mutated


# ---------------------------------------------------------------------------------------------------------------
# Layer 1: token_refresh_type and credentials
# ---------------------------------------------------------------------------------------------------------------


def test_token_refresh_type_is_kept_as_written():
    normalized, error = _normalize({"token_refresh_type": " Refresh "})

    assert error is None
    assert normalized == {"token_refresh_type": " Refresh "}


@pytest.mark.parametrize("value", [1, True, None, ["refresh"]])
def test_token_refresh_type_must_be_a_string(value):
    assert "'config.token_refresh_type' must be a string" in _error_for({"token_refresh_type": value})


@pytest.mark.parametrize("key", ["client_id", "client_secret", "refresh_token"])
@pytest.mark.parametrize("value", [123, 7.5, True, None, ["a"]])
def test_credentials_must_be_strings_with_a_quote_hint(key, value):
    error = _error_for({key: value})

    assert f"'config.{key}'" in error
    assert "quote" in error


@pytest.mark.parametrize("key", ["client_id", "client_secret", "refresh_token"])
def test_credentials_are_never_converted(key):
    normalized, error = _normalize({key: "007"})

    assert error is None
    assert normalized == {key: "007"}


# ---------------------------------------------------------------------------------------------------------------
# Layer 1: expires_in
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value, expected",
    [
        (1774132800, "1774132800"),
        ("1774132800", "1774132800"),
        (" 1774132800 ", " 1774132800 "),
        ("+5", "+5"),
        ("-5", "-5"),
        (0, "0"),
        ("", ""),
        ("  ", "  "),
        (2**63 - 1, str(2**63 - 1)),
        (-(2**63), str(-(2**63))),
    ],
)
def test_expires_in_is_a_decimal_string(value, expected):
    normalized, error = _normalize({"expires_in": value})

    assert error is None
    assert normalized == {"expires_in": expected}


@pytest.mark.parametrize(
    "value",
    [
        1774132800.0,
        True,
        False,
        None,
        "abc",
        "1.5",
        "1_000",
        "１２３",  # fullwidth digits, accepted by Python int() but not by Go ParseInt
        "0x10",
        "1e9",
        "--1",
        "9223372036854775808",
        "-9223372036854775809",
        2**63,
        -(2**63) - 1,
    ],
)
def test_expires_in_rejects_invalid_values(value):
    assert "'config.expires_in'" in _error_for({"expires_in": value})


# ---------------------------------------------------------------------------------------------------------------
# Layer 1: token_refresh_config
# ---------------------------------------------------------------------------------------------------------------


def test_mapping_and_json_string_produce_identical_compact_json():
    parsed = _refresh_object(headers={"Content-Type": "application/x-www-form-urlencoded"}, expires_in_default=3600)

    from_mapping, mapping_error = _normalize({"token_refresh_config": parsed})
    from_string, string_error = _normalize({"token_refresh_config": json.dumps(parsed, indent=2)})

    assert mapping_error is None and string_error is None
    assert from_mapping == from_string
    assert from_mapping == {"token_refresh_config": _compact(parsed)}


def test_compact_json_keeps_key_order_and_non_ascii_text():
    parsed = {"url": "https://partner.example.com/token", "body": "nome=João", "method": "POST"}

    normalized, error = _normalize({"token_refresh_config": parsed})

    assert error is None
    assert normalized == {
        "token_refresh_config": '{"url":"https://partner.example.com/token","body":"nome=João","method":"POST"}'
    }


@pytest.mark.parametrize(
    "value",
    [
        "not json",
        "",
        "[1, 2]",
        '"text"',
        "123",
        "null",
        '{"url": NaN}',
        '{"url": Infinity}',
        '{"url": -Infinity}',
        42,
        True,
        None,
        ["url"],
    ],
)
def test_token_refresh_config_rejects_values_that_are_not_an_object(value):
    assert "'config.token_refresh_config'" in _error_for({"token_refresh_config": value})


def test_token_refresh_config_rejects_non_string_keys():
    assert "'config.token_refresh_config'" in _error_for({"token_refresh_config": {1: "a"}})


def test_token_refresh_config_rejects_values_json_cannot_represent():
    import datetime

    error = _error_for({"token_refresh_config": {"url": "https://x.example.com", "when": datetime.date(2026, 1, 1)}})

    assert "'config.token_refresh_config'" in error


def test_token_refresh_config_rejects_nan_in_a_mapping():
    assert "'config.token_refresh_config'" in _error_for({"token_refresh_config": {"x": float("nan")}})


@pytest.mark.parametrize(
    "overrides, path",
    [
        ({"when": "any"}, "when"),
        ({"when": ["any"]}, "when"),
        ({"when": {"match": 1}}, "when.match"),
        ({"when": {"status_codes": [True]}}, "when.status_codes"),
        ({"when": {"status_codes": [401.0]}}, "when.status_codes"),
        ({"when": {"status_codes": ["401"]}}, "when.status_codes"),
        ({"when": {"status_codes": "401"}}, "when.status_codes"),
        ({"when": {"status_codes": 401}}, "when.status_codes"),
        ({"when": {"body_contains": "x"}}, "when.body_contains"),
        ({"when": {"body_contains": [1]}}, "when.body_contains"),
        ({"when": {"expired": "true"}}, "when.expired"),
        ({"when": {"expired": 1}}, "when.expired"),
        ({"method": 1}, "method"),
        ({"url": 1}, "url"),
        ({"body": {"a": "b"}}, "body"),
        ({"token_field": 1}, "token_field"),
        ({"refresh_token_field": []}, "refresh_token_field"),
        ({"expires_in_field": 3600}, "expires_in_field"),
        ({"headers": "Content-Type: x"}, "headers"),
        ({"headers": {"Content-Type": 1}}, "headers"),
        ({"headers": ["a"]}, "headers"),
        ({"expires_in_default": 7200.0}, "expires_in_default"),
        ({"expires_in_default": "7200"}, "expires_in_default"),
        ({"expires_in_default": True}, "expires_in_default"),
    ],
)
def test_token_refresh_config_typed_fields(overrides, path):
    error = _error_for({"token_refresh_config": _refresh_object(**overrides)})

    assert f"'config.token_refresh_config.{path}'" in error


def test_typed_fields_are_checked_even_when_disabled():
    config = {"token_refresh_enabled": "false", "token_refresh_config": _refresh_object(when={"expired": "true"})}

    assert "'config.token_refresh_config.when.expired'" in _error_for(config)


def test_null_typed_fields_count_as_unset():
    parsed = _refresh_object(headers=None, body=None, expires_in_default=None, when={"expired": None})

    normalized, error = _normalize({"token_refresh_config": parsed})

    assert error is None
    assert normalized is not None


def test_unknown_keys_inside_token_refresh_config_are_kept():
    parsed = _refresh_object(custom_option={"a": 1})

    normalized, error = _normalize({"token_refresh_config": parsed})

    assert error is None
    assert normalized == {"token_refresh_config": _compact(parsed)}


# ---------------------------------------------------------------------------------------------------------------
# Error formats
# ---------------------------------------------------------------------------------------------------------------


def test_error_formats_for_create_and_update():
    config = {"refresh_token": 1}

    assert _error_for(config, create_error_format(2)) == (
        "Channel at index 2: 'config.refresh_token' must be a string; quote the value in the file "
        "in the channel definition file"
    )
    assert _error_for(config, UPDATE_FILE_ERROR_FORMAT) == (
        "'config.refresh_token' must be a string; quote the value in the file in the config file"
    )


def test_layer_1_reports_the_first_failure_in_a_fixed_order():
    error = _error_for({"expires_in": "x", "token_refresh_enabled": "on"})

    assert "'config.token_refresh_enabled'" in error


# ---------------------------------------------------------------------------------------------------------------
# Layer 2
# ---------------------------------------------------------------------------------------------------------------


def _layer2_error(config, error_format=CREATE_FORMAT):
    error = validate_effective_config(config, error_format)
    assert error
    return error


def test_valid_refresh_config_passes_layer_2():
    assert validate_effective_config(_valid_refresh_config(), CREATE_FORMAT) is None


def test_valid_custom_config_passes_layer_2():
    config = _valid_refresh_config(
        token_refresh_type="custom",
        token_refresh_config=_compact(_refresh_object(body="grant_type=client_credentials")),
    )
    config.pop("refresh_token")

    assert validate_effective_config(config, CREATE_FORMAT) is None


@pytest.mark.parametrize(
    "overrides, path",
    [
        ({"token_refresh_type": None}, "token_refresh_type"),
        ({"token_refresh_type": ""}, "token_refresh_type"),
        ({"token_refresh_type": "oauth"}, "token_refresh_type"),
        ({"token_refresh_type": 7}, "token_refresh_type"),
        ({"token_refresh_config": None}, "token_refresh_config"),
        ({"token_refresh_config": ""}, "token_refresh_config"),
        ({"token_refresh_config": "{}"}, "token_refresh_config"),
        ({"token_refresh_config": "not json"}, "token_refresh_config"),
        ({"token_refresh_config": "[1]"}, "token_refresh_config"),
        ({"token_refresh_config": {"url": "https://x.example.com"}}, "token_refresh_config"),  # stored non-string
        ({"token_refresh_config": _compact({"when": {"match": "any"}})}, "token_refresh_config.url"),
        ({"token_refresh_config": _compact({"url": ""})}, "token_refresh_config.url"),
        ({"token_refresh_config": _compact({"url": "ftp://partner.example.com"})}, "token_refresh_config.url"),
        ({"token_refresh_config": _compact({"url": "partner.example.com/token"})}, "token_refresh_config.url"),
        (
            {"token_refresh_config": _compact({"url": "https://x.example.com", "when": {"match": "all"}})},
            "token_refresh_config.when.match",
        ),
        ({"refresh_token": None}, "refresh_token"),
        ({"refresh_token": ""}, "refresh_token"),
        ({"refresh_token": "   "}, "refresh_token"),
        ({"refresh_token": 123}, "refresh_token"),  # stored non-string counts as absent
        ({"expires_in": "abc"}, "expires_in"),
        ({"expires_in": "1_000"}, "expires_in"),
        ({"expires_in": "１２３"}, "expires_in"),
        ({"expires_in": "9223372036854775808"}, "expires_in"),
        ({"expires_in": "1.5"}, "expires_in"),
    ],
)
def test_layer_2_rejects(overrides, path):
    config = _valid_refresh_config(**overrides)

    assert f"'config.{path}'" in _layer2_error(config)


@pytest.mark.parametrize("body", [None, "", "   ", "\n\t"])
def test_custom_requires_a_non_empty_body(body):
    parsed = _refresh_object() if body is None else _refresh_object(body=body)
    config = _valid_refresh_config(token_refresh_type="custom", token_refresh_config=_compact(parsed))

    assert "'config.token_refresh_config.body'" in _layer2_error(config)


def test_layer_2_accepts_the_type_after_trim_and_lower_casing():
    config = _valid_refresh_config(token_refresh_type=" REFRESH ")

    assert validate_effective_config(config, CREATE_FORMAT) is None


def test_layer_2_accepts_match_after_trim_and_lower_casing_and_empty_match():
    for match in (" ANY ", ""):
        config = _valid_refresh_config(token_refresh_config=_compact(_refresh_object(when={"match": match})))
        assert validate_effective_config(config, CREATE_FORMAT) is None


def test_layer_2_accepts_an_empty_expires_in():
    assert validate_effective_config(_valid_refresh_config(expires_in=""), CREATE_FORMAT) is None
    assert validate_effective_config(_valid_refresh_config(expires_in=None), CREATE_FORMAT) is None


def test_layer_2_checks_the_typed_fields_of_a_stored_config():
    config = _valid_refresh_config(token_refresh_config=_compact(_refresh_object(headers={"A": 1})))

    assert "'config.token_refresh_config.headers'" in _layer2_error(config)


def test_a_config_breaking_two_rules_reports_the_earlier_one():
    # type is invalid (rule 1) and url is missing (rule 3): rule 1 wins.
    config = _valid_refresh_config(token_refresh_type="oauth", token_refresh_config=_compact({"when": {}}))
    assert "'config.token_refresh_type'" in _layer2_error(config)

    # url is missing (rule 3) and refresh_token is missing (rule 6): rule 3 wins.
    config = _valid_refresh_config(token_refresh_config=_compact({"when": {}}), refresh_token="")
    assert "'config.token_refresh_config.url'" in _layer2_error(config)

    # refresh_token is missing (rule 6) and expires_in is invalid (rule 7): rule 6 wins.
    config = _valid_refresh_config(refresh_token="", expires_in="abc")
    assert "'config.refresh_token'" in _layer2_error(config)


@pytest.mark.parametrize("enabled", ["false", "0", "no", "", None, True])
def test_disabled_config_skips_layer_2(enabled):
    config = {"token_refresh_enabled": enabled, "token_refresh_type": "nonsense", "token_refresh_config": "nope"}

    assert validate_effective_config(config, CREATE_FORMAT) is None


def test_missing_enabled_key_skips_layer_2():
    assert validate_effective_config({"token_refresh_type": "nonsense"}, CREATE_FORMAT) is None


def test_layer_2_error_formats():
    config = _valid_refresh_config(refresh_token="")

    assert validate_effective_config(config, create_error_format(1)) == (
        "Channel at index 1: 'config.refresh_token' is required when token_refresh_type is 'refresh' "
        "in the channel definition file"
    )
    merged_error = validate_effective_config(config, UPDATE_MERGED_ERROR_FORMAT)
    assert merged_error is not None
    assert merged_error.endswith("in the config after merging with the stored channel config")
    assert "Channel at index" not in merged_error


def test_errors_never_contain_input_values():
    secret_inputs = {
        "send_authorization": "Bearer fake-access-token",
        "token_refresh_enabled": "true",
        "token_refresh_type": "refresh",
        "token_refresh_config": {
            "url": f"https://user:{FAKE_URL_PASSWORD}@partner.example.com/oauth/token?secret={FAKE_URL_PASSWORD}",
            "headers": {"Authorization": FAKE_HEADER_SECRET, "X": 1},
            "body": FAKE_BODY_SECRET,
        },
        "client_secret": 1234,
        "refresh_token": FAKE_REFRESH_TOKEN,
    }
    _, layer_1_error = _normalize(secret_inputs)

    layer_2_config = {**secret_inputs, "token_refresh_config": _compact({"url": "ftp://x", "body": FAKE_BODY_SECRET})}
    layer_2_config["client_secret"] = FAKE_CLIENT_SECRET
    layer_2_error = validate_effective_config(layer_2_config, CREATE_FORMAT)

    for error in (layer_1_error, layer_2_error):
        assert error
        for secret in (*FAKE_SECRETS, "1234", "fake-access-token"):
            assert secret not in error


# ---------------------------------------------------------------------------------------------------------------
# Warnings
# ---------------------------------------------------------------------------------------------------------------


def test_a_clean_config_has_no_warnings():
    assert collect_warnings(_valid_refresh_config()) == []


def test_a_disabled_config_has_no_warnings():
    config = _valid_refresh_config(token_refresh_enabled="false", send_authorization="Basic xyz", expires_in="3600")

    assert collect_warnings(config) == []


@pytest.mark.parametrize("value", ["Basic xyz", "", "bearer lower", "Bearer", "Token abc", None, 123])
def test_warning_for_send_authorization_without_bearer_prefix(value):
    warnings = collect_warnings(_valid_refresh_config(send_authorization=value))

    assert len(warnings) == 1
    assert "send_authorization" in warnings[0]


def test_warning_when_send_authorization_is_missing():
    config = _valid_refresh_config()
    del config["send_authorization"]

    assert len(collect_warnings(config)) == 1


def test_no_warning_for_a_bearer_send_authorization():
    assert collect_warnings(_valid_refresh_config(send_authorization="Bearer abc")) == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"when": {"match": "any", "expired": True}},
        {"when": {"match": "any", "expired": True}, "expires_in_field": "  "},
        {"when": {"match": "any", "expired": True}, "expires_in_default": 0},
        {"when": {"match": "any", "expired": True}, "expires_in_default": -5},
    ],
)
def test_warning_for_expired_without_field_or_default(overrides):
    config = _valid_refresh_config(token_refresh_config=_compact(_refresh_object(**overrides)))

    warnings = collect_warnings(config)

    assert len(warnings) == 1
    assert "when.expired" in warnings[0]


@pytest.mark.parametrize(
    "overrides",
    [
        {"when": {"match": "any", "expired": True}, "expires_in_field": "expires_in"},
        {"when": {"match": "any", "expired": True}, "expires_in_default": 7200},
        {"when": {"match": "any", "expired": False}},
        {"when": {"match": "any"}},
    ],
)
def test_no_expired_warning_when_the_expiry_source_is_set_or_expired_is_off(overrides):
    config = _valid_refresh_config(token_refresh_config=_compact(_refresh_object(**overrides)))

    assert collect_warnings(config) == []


def test_warning_for_status_codes_besides_401_and_403():
    parsed = _refresh_object(when={"match": "any", "status_codes": [401, 500, 403, 404, 500]})

    warnings = collect_warnings(_valid_refresh_config(token_refresh_config=_compact(parsed)))

    assert len(warnings) == 1
    assert "404, 500" in warnings[0]
    assert "401, " not in warnings[0]


@pytest.mark.parametrize("codes", [[401], [403], [401, 403], []])
def test_no_status_code_warning_for_401_and_403_only(codes):
    parsed = _refresh_object(when={"match": "any", "status_codes": codes})

    assert collect_warnings(_valid_refresh_config(token_refresh_config=_compact(parsed))) == []


@pytest.mark.parametrize("value", ["3600", "0", "999999999", "-5"])
def test_warning_for_an_expires_in_that_looks_like_a_duration(value):
    warnings = collect_warnings(_valid_refresh_config(expires_in=value))

    assert len(warnings) == 1
    assert f"({int(value)})" in warnings[0]


@pytest.mark.parametrize("value", ["1000000000", "1774132800", "", None])
def test_no_duration_warning_for_a_timestamp_or_empty_value(value):
    assert collect_warnings(_valid_refresh_config(expires_in=value)) == []


def test_all_four_shared_warnings_can_fire_together():
    parsed = _refresh_object(when={"match": "any", "status_codes": [401, 500], "expired": True})
    config = _valid_refresh_config(
        send_authorization="Basic xyz",
        token_refresh_config=_compact(parsed),
        expires_in="3600",
    )

    warnings = collect_warnings(config)

    assert len(warnings) == 4
    assert "send_authorization" in warnings[0]
    assert "when.expired" in warnings[1]
    assert "when.status_codes" in warnings[2]
    assert "expires_in" in warnings[3]


def test_warnings_never_contain_a_secret():
    parsed = _refresh_object(
        url=f"https://user:{FAKE_URL_PASSWORD}@partner.example.com/token",
        headers={"Authorization": FAKE_HEADER_SECRET},
        body=FAKE_BODY_SECRET,
        when={"match": "any", "status_codes": [401, 500], "expired": True},
    )
    config = _valid_refresh_config(
        send_authorization=f"Basic {FAKE_CLIENT_SECRET}",
        token_refresh_config=_compact(parsed),
        refresh_token=FAKE_REFRESH_TOKEN,
        client_secret=FAKE_CLIENT_SECRET,
        expires_in="3600",
    )

    warnings = collect_warnings(config)
    overwrite = overwrite_warning({"refresh_token": FAKE_REFRESH_TOKEN}, config)

    assert len(warnings) == 4 and overwrite
    for text in (*warnings, overwrite):
        for secret in FAKE_SECRETS:
            assert secret not in text


# ---------------------------------------------------------------------------------------------------------------
# Overwrite warning (update only)
# ---------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("key", ["send_authorization", "refresh_token", "expires_in"])
def test_overwrite_warning_names_the_key(key):
    warning = overwrite_warning({key: "x"}, _valid_refresh_config())

    assert warning
    assert f"'{key}'" in warning
    assert "rewrites" in warning


def test_overwrite_warning_names_every_key_the_file_sets():
    file_config = {"expires_in": "1", "refresh_token": "x", "send_authorization": "Bearer y", "send_url": "z"}

    warning = overwrite_warning(file_config, _valid_refresh_config())

    assert warning
    assert "'send_authorization', 'refresh_token', 'expires_in'" in warning
    assert "send_url" not in warning


def test_no_overwrite_warning_when_the_file_has_none_of_the_keys():
    assert overwrite_warning({"token_refresh_type": "custom"}, _valid_refresh_config()) is None


def test_no_overwrite_warning_when_the_stored_config_is_not_enabled():
    stored = _valid_refresh_config(token_refresh_enabled="false")

    assert overwrite_warning({"send_authorization": "Bearer x", "token_refresh_enabled": "true"}, stored) is None
    assert overwrite_warning({"send_authorization": "Bearer x"}, {}) is None


def test_no_overwrite_warning_when_the_file_disables_refresh():
    file_config = {"send_authorization": "Bearer x", "token_refresh_enabled": "false"}

    assert overwrite_warning(file_config, _valid_refresh_config()) is None


def test_overwrite_warning_when_the_file_keeps_refresh_enabled():
    file_config = {"send_authorization": "Bearer x", "token_refresh_enabled": "true"}

    assert overwrite_warning(file_config, _valid_refresh_config()) is not None


# ---------------------------------------------------------------------------------------------------------------
# Display helper
# ---------------------------------------------------------------------------------------------------------------


def _display_object():
    return {
        "method": "POST",
        "url": f"https://user:{FAKE_URL_PASSWORD}@partner.example.com/oauth/token?client=abc&secret=xyz&flag",
        "headers": {"Authorization": FAKE_HEADER_SECRET, "Content-Type": "application/json"},
        "body": FAKE_BODY_SECRET,
        "when": {"match": "any", "status_codes": [401], "expired": True},
        "token_field": "access_token",
        "refresh_token_field": "refresh_token",
        "expires_in_field": "expires_in",
        "expires_in_default": 7200,
    }


@pytest.mark.parametrize("as_string", [True, False])
def test_display_masks_the_secret_parts_by_default(as_string):
    value = json.dumps(_display_object()) if as_string else _display_object()

    masked = mask_token_refresh_config(value, show_secrets=False)

    assert masked["body"] == MASKED_VALUE
    assert masked["headers"] == {"Authorization": MASKED_VALUE, "Content-Type": MASKED_VALUE}
    assert masked["url"] == "https://****@partner.example.com/oauth/token?client=****&secret=****&****"
    serialized = json.dumps(masked)
    for secret in (FAKE_BODY_SECRET, FAKE_HEADER_SECRET, FAKE_URL_PASSWORD, "abc", "xyz"):
        assert secret not in serialized


def test_display_keeps_names_and_non_secret_parts_visible():
    masked = mask_token_refresh_config(json.dumps(_display_object()), show_secrets=False)

    assert masked["method"] == "POST"
    assert masked["when"] == {"match": "any", "status_codes": [401], "expired": True}
    assert masked["token_field"] == "access_token"
    assert masked["refresh_token_field"] == "refresh_token"
    assert masked["expires_in_field"] == "expires_in"
    assert masked["expires_in_default"] == 7200
    assert list(masked["headers"]) == ["Authorization", "Content-Type"]
    assert "partner.example.com/oauth/token" in masked["url"]
    assert list(masked) == list(_display_object())


def test_display_does_not_mask_an_empty_body_or_a_url_without_secret_parts():
    value = {"url": "https://partner.example.com/oauth/token", "body": "", "headers": {}}

    masked = mask_token_refresh_config(value, show_secrets=False)

    assert masked == value


@pytest.mark.parametrize("url_field", [{}, {"url": ""}, {"url": None}, {"url": 123}])
def test_display_leaves_a_missing_empty_or_non_string_url_unchanged(url_field):
    value = {"method": "POST", "headers": {}, **url_field}

    masked = mask_token_refresh_config(value, show_secrets=False)

    assert masked == value


def test_display_masks_a_headers_value_that_is_not_an_object():
    masked = mask_token_refresh_config({"url": "https://x.example.com", "headers": "Authorization: secret"}, False)

    assert masked["headers"] == MASKED_VALUE


def test_display_masks_an_unparsable_url():
    masked = mask_token_refresh_config({"url": "http://[::1/token?x=1"}, False)

    assert masked["url"] == MASKED_VALUE


def test_display_with_show_secrets_masks_nothing_and_returns_an_object():
    shown = mask_token_refresh_config(json.dumps(_display_object()), show_secrets=True)

    assert shown == _display_object()


@pytest.mark.parametrize("value", ["not json", "[1, 2]", "", '{"url": NaN}', 42, None, ["a"]])
def test_display_of_an_unparsable_value_is_masked_by_default_and_raw_with_show_secrets(value):
    assert mask_token_refresh_config(value, show_secrets=False) == MASKED_VALUE
    assert mask_token_refresh_config(value, show_secrets=True) == value
