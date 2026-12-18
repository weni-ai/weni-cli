"""Validation, normalization and display rules for the E2 OAuth2 token refresh keys.

Courier (weni-ai/courier, ExternalV2 handler) reads seven string keys from the channel config to refresh the
access token on its own. This module applies Courier's parsing rules before the CLI writes those keys, so that a
YAML boolean, a YAML number or a missing cross-field value is reported here instead of silently disabling the
feature (or failing every send) at runtime.

Everything here is pure: no I/O, no printing. Messages name fields and rules, and never carry an input value,
because the keys hold credentials.

Two layers, like Courier:

* Layer 1 (``normalize_refresh_keys``) normalizes what the user supplies. It runs on any configured config.
* Layer 2 (``validate_effective_config``) applies Courier's parsing rules to the effective config. It runs only
  when the effective config is enabled.
"""

import json
import re
from dataclasses import dataclass
from typing import Any, Mapping, NoReturn, Optional
from urllib.parse import urlsplit, urlunsplit

KEY_ENABLED = "token_refresh_enabled"
KEY_TYPE = "token_refresh_type"
KEY_CONFIG = "token_refresh_config"
KEY_REFRESH_TOKEN = "refresh_token"
KEY_EXPIRES_IN = "expires_in"
KEY_CLIENT_ID = "client_id"
KEY_CLIENT_SECRET = "client_secret"
KEY_SEND_AUTHORIZATION = "send_authorization"

REFRESH_KEYS = (
    KEY_ENABLED,
    KEY_TYPE,
    KEY_CONFIG,
    KEY_REFRESH_TOKEN,
    KEY_EXPIRES_IN,
    KEY_CLIENT_ID,
    KEY_CLIENT_SECRET,
)

# refresh_token, expires_in, client_id and client_secret are generic names, so they never activate the feature
# on their own. Only these three do.
ACTIVATING_KEYS = (KEY_ENABLED, KEY_TYPE, KEY_CONFIG)

# Keys that Courier rewrites after each refresh. Sending a stale copy can break a rotating refresh-token chain.
COURIER_REWRITTEN_KEYS = (KEY_SEND_AUTHORIZATION, KEY_REFRESH_TOKEN, KEY_EXPIRES_IN)

CREDENTIAL_KEYS = (KEY_REFRESH_TOKEN, KEY_CLIENT_ID, KEY_CLIENT_SECRET)

# Courier treats any other value as off. The CLI rejects the unknown ones so that "on" or "enabled" cannot
# silently disable the feature.
ENABLED_VALUES = frozenset({"true", "1", "yes"})
OFF_VALUES = frozenset({"false", "0", "no"})

TYPE_CUSTOM = "custom"
TYPE_REFRESH = "refresh"
REFRESH_TYPES = (TYPE_CUSTOM, TYPE_REFRESH)

BEARER_PREFIX = "Bearer "
MASKED_VALUE = "****"

# An absolute unix timestamp in seconds. Anything below looks like a duration (for example 3600).
MIN_ABSOLUTE_TIMESTAMP = 1_000_000_000

# Courier recommends refreshing on these statuses only. Others can deliver the same message twice.
ALLOWED_STATUS_CODES = frozenset({401, 403})

MATCH_ANY = "any"
URL_PREFIXES = ("http://", "https://")

# ASCII only on purpose: Python's int() accepts "1_000" and non-ASCII digits, Go's ParseInt (Courier) does not.
EXPIRES_IN_PATTERN = re.compile(r"[+-]?[0-9]+", re.ASCII)
INT64_MIN = -(2**63)
INT64_MAX = 2**63 - 1

CONFIG_STRING_FIELDS = ("method", "url", "body", "token_field", "refresh_token_field", "expires_in_field")

CONFIG_PATH = f"config.{KEY_CONFIG}"


@dataclass(frozen=True)
class ErrorFormat:
    """Where an error is reported, so the same rules produce the message each command needs."""

    prefix: str = ""
    suffix: str = ""

    def render(self, path: str, problem: str) -> str:
        return f"{self.prefix}'{path}' {problem}{self.suffix}"


def create_error_format(channel_index: int) -> ErrorFormat:
    """Format used by ``weni channel create`` (matches ``validate_channel_definition_schema``)."""
    return ErrorFormat(
        prefix=f"Channel at index {channel_index}: ",
        suffix=" in the channel definition file",
    )


UPDATE_FILE_ERROR_FORMAT = ErrorFormat(suffix=" in the config file")
UPDATE_MERGED_ERROR_FORMAT = ErrorFormat(suffix=" in the config after merging with the stored channel config")


class _Violation(Exception):
    """A broken rule. ``problem`` never contains an input value."""

    def __init__(self, path: str, problem: str):
        super().__init__(problem)
        self.path = path
        self.problem = problem


def _fail(path: str, problem: str) -> NoReturn:
    raise _Violation(path, problem)


# ---------------------------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------------------------


def _is_int(value: Any) -> bool:
    # bool is a subclass of int in Python, but "true" is not a valid integer for Courier.
    return isinstance(value, int) and not isinstance(value, bool)


def _fits_int64(value: int) -> bool:
    return INT64_MIN <= value <= INT64_MAX


def _is_int64(value: Any) -> bool:
    return _is_int(value) and _fits_int64(value)


def _is_int64_string(text: str) -> bool:
    candidate = text.strip()
    return bool(EXPIRES_IN_PATTERN.fullmatch(candidate)) and _fits_int64(int(candidate))


def _reject_constant(name: str) -> NoReturn:
    # json.loads accepts NaN and Infinity by default; Go's decoder does not.
    raise ValueError("non-finite JSON number")


def _loads_object(text: str) -> Optional[dict]:
    """Decode a JSON object, or return None when the text is not valid JSON or not an object."""
    try:
        decoded = json.loads(text, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return None
    return decoded if isinstance(decoded, dict) else None


def _is_json_compatible(value: Any) -> bool:
    """True when value holds only string keys and values JSON can represent (no dates, no NaN)."""
    if value is None or isinstance(value, (bool, str, int)):
        return True
    if isinstance(value, float):
        return value == value and value not in (float("inf"), float("-inf"))
    if isinstance(value, list):
        return all(_is_json_compatible(item) for item in value)
    if isinstance(value, dict):
        return all(isinstance(key, str) and _is_json_compatible(item) for key, item in value.items())
    return False


def _compact_json(value: Mapping[str, Any]) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _text(value: Any) -> str:
    """A stored non-string counts as absent, as it does in Courier."""
    return value if isinstance(value, str) else ""


# ---------------------------------------------------------------------------------------------------------------
# Detection
# ---------------------------------------------------------------------------------------------------------------


def is_configured(config: Mapping[str, Any]) -> bool:
    """True when at least one activating key is present. Only then is the config inspected."""
    return any(key in config for key in ACTIVATING_KEYS)


def is_enabled(config: Mapping[str, Any]) -> bool:
    """True when token_refresh_enabled is true, 1 or yes (after trim and lower-casing)."""
    return _text(config.get(KEY_ENABLED)).strip().lower() in ENABLED_VALUES


def has_refresh_related_key(config: Mapping[str, Any]) -> bool:
    """True when the config carries one of the seven keys or send_authorization."""
    return any(key in config for key in (*REFRESH_KEYS, KEY_SEND_AUTHORIZATION))


# ---------------------------------------------------------------------------------------------------------------
# Layer 1: normalize the supplied keys
# ---------------------------------------------------------------------------------------------------------------


def _check_typed_fields(parsed: Mapping[str, Any]) -> None:
    """A wrong type inside token_refresh_config is a permanent send error at Courier, so it is rejected here.

    ``None`` or absent means unset. Key names are matched in lower case, as in the contract.
    """
    for field in CONFIG_STRING_FIELDS:
        value = parsed.get(field)
        if value is not None and not isinstance(value, str):
            _fail(f"{CONFIG_PATH}.{field}", "must be a string")

    headers = parsed.get("headers")
    if headers is not None and not (isinstance(headers, dict) and all(isinstance(v, str) for v in headers.values())):
        _fail(f"{CONFIG_PATH}.headers", "must be an object with string values")

    expires_in_default = parsed.get("expires_in_default")
    if expires_in_default is not None and not _is_int64(expires_in_default):
        _fail(f"{CONFIG_PATH}.expires_in_default", "must be an integer")

    when = parsed.get("when")
    if when is None:
        return
    if not isinstance(when, dict):
        _fail(f"{CONFIG_PATH}.when", "must be an object")

    match = when.get("match")
    if match is not None and not isinstance(match, str):
        _fail(f"{CONFIG_PATH}.when.match", "must be a string")

    status_codes = when.get("status_codes")
    if status_codes is not None and not (isinstance(status_codes, list) and all(map(_is_int64, status_codes))):
        _fail(f"{CONFIG_PATH}.when.status_codes", "must be a list of integers")

    body_contains = when.get("body_contains")
    if body_contains is not None and not (
        isinstance(body_contains, list) and all(isinstance(item, str) for item in body_contains)
    ):
        _fail(f"{CONFIG_PATH}.when.body_contains", "must be a list of strings")

    expired = when.get("expired")
    if expired is not None and not isinstance(expired, bool):
        _fail(f"{CONFIG_PATH}.when.expired", "must be a boolean")


def _normalize_enabled(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if _is_int(value) and value in (0, 1):
        return str(value)
    if isinstance(value, str) and value.strip().lower() in ENABLED_VALUES | OFF_VALUES:
        return value
    _fail(
        f"config.{KEY_ENABLED}",
        "must be one of true, false, 1, 0, yes or no (a string, a boolean, or the integer 0 or 1)",
    )


def _normalize_type(value: Any) -> str:
    if not isinstance(value, str):
        _fail(f"config.{KEY_TYPE}", "must be a string")
    return value


def _normalize_config_value(value: Any) -> str:
    if isinstance(value, dict):
        if not _is_json_compatible(value):
            _fail(CONFIG_PATH, "must have string keys and values that JSON can represent (quote dates and similar)")
        parsed = value
    elif isinstance(value, str):
        decoded = _loads_object(value)
        if decoded is None:
            _fail(CONFIG_PATH, "must be valid JSON holding an object")
        parsed = decoded
    else:
        _fail(CONFIG_PATH, "must be an object or a JSON string holding an object")

    _check_typed_fields(parsed)
    return _compact_json(parsed)


def _normalize_credential(key: str, value: Any) -> str:
    if not isinstance(value, str):
        # YAML 1.1 is lossy for unquoted values (007 becomes 7, yes becomes true), so a credential is never converted.
        _fail(f"config.{key}", "must be a string; quote the value in the file")
    return value


def _normalize_expires_in(value: Any) -> str:
    problem = "must be an integer unix timestamp in seconds (as a number or a quoted string) that fits in 64 bits"
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        _fail(f"config.{KEY_EXPIRES_IN}", problem)
    if isinstance(value, int):
        if not _fits_int64(value):
            _fail(f"config.{KEY_EXPIRES_IN}", problem)
        return str(value)
    # An empty string counts as absent and is sent as written.
    if value.strip() and not _is_int64_string(value):
        _fail(f"config.{KEY_EXPIRES_IN}", problem)
    return value


def normalize_refresh_keys(
    config: Mapping[str, Any], error_format: ErrorFormat
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Layer 1: normalize the refresh keys the user supplied.

    Only the seven keys are touched, and only when present. Everything else is kept as written.

    Returns:
        (normalized_config, None) on success, (None, error_message) on the first violation.
    """
    normalized = dict(config)
    try:
        if KEY_ENABLED in normalized:
            normalized[KEY_ENABLED] = _normalize_enabled(normalized[KEY_ENABLED])
        if KEY_TYPE in normalized:
            normalized[KEY_TYPE] = _normalize_type(normalized[KEY_TYPE])
        if KEY_CONFIG in normalized:
            normalized[KEY_CONFIG] = _normalize_config_value(normalized[KEY_CONFIG])
        for key in CREDENTIAL_KEYS:
            if key in normalized:
                normalized[key] = _normalize_credential(key, normalized[key])
        if KEY_EXPIRES_IN in normalized:
            normalized[KEY_EXPIRES_IN] = _normalize_expires_in(normalized[KEY_EXPIRES_IN])
    except _Violation as violation:
        return None, error_format.render(violation.path, violation.problem)
    return normalized, None


# ---------------------------------------------------------------------------------------------------------------
# Layer 2: Courier's parsing rules on the effective config
# ---------------------------------------------------------------------------------------------------------------


def _check_effective(config: Mapping[str, Any]) -> None:
    """Courier's order, first failure wins. Stored non-strings count as absent."""
    refresh_type = _text(config.get(KEY_TYPE)).strip().lower()
    if refresh_type not in REFRESH_TYPES:
        _fail(f"config.{KEY_TYPE}", f"must be '{TYPE_CUSTOM}' or '{TYPE_REFRESH}' when {KEY_ENABLED} is true")

    parsed = _loads_object(_text(config.get(KEY_CONFIG)))
    if not parsed:
        _fail(CONFIG_PATH, f"is required and must be a non-empty JSON object when {KEY_ENABLED} is true")
    _check_typed_fields(parsed)

    url = _text(parsed.get("url"))
    if not url:
        _fail(f"{CONFIG_PATH}.url", f"is required when {KEY_ENABLED} is true")
    if not url.startswith(URL_PREFIXES):
        _fail(f"{CONFIG_PATH}.url", "must start with http:// or https://")

    when = parsed.get("when") or {}
    if _text(when.get("match")).strip().lower() not in ("", MATCH_ANY):
        _fail(f"{CONFIG_PATH}.when.match", f"must be empty or '{MATCH_ANY}'")

    if refresh_type == TYPE_CUSTOM and not _text(parsed.get("body")).strip():
        _fail(f"{CONFIG_PATH}.body", f"is required when {KEY_TYPE} is '{TYPE_CUSTOM}'")

    if refresh_type == TYPE_REFRESH and not _text(config.get(KEY_REFRESH_TOKEN)).strip():
        _fail(f"config.{KEY_REFRESH_TOKEN}", f"is required when {KEY_TYPE} is '{TYPE_REFRESH}'")

    expires_in = _text(config.get(KEY_EXPIRES_IN))
    if expires_in.strip() and not _is_int64_string(expires_in):
        _fail(f"config.{KEY_EXPIRES_IN}", "must be a base-10 integer that fits in 64 bits")


def validate_effective_config(config: Mapping[str, Any], error_format: ErrorFormat) -> Optional[str]:
    """Layer 2: apply Courier's parsing rules. A disabled or absent config is not checked.

    Returns:
        An error message, or None when the config is valid or not enabled.
    """
    if not is_enabled(config):
        return None
    try:
        _check_effective(config)
    except _Violation as violation:
        return error_format.render(violation.path, violation.problem)
    return None


# ---------------------------------------------------------------------------------------------------------------
# Warnings (never block)
# ---------------------------------------------------------------------------------------------------------------


def collect_warnings(config: Mapping[str, Any]) -> list[str]:
    """Warnings for an enabled effective config that already passed both layers.

    Texts name keys, status codes and the non-secret expires_in number, never a secret or an input value.
    """
    if not is_enabled(config):
        return []

    parsed: dict[str, Any] = _loads_object(_text(config.get(KEY_CONFIG))) or {}
    raw_when: Any = parsed.get("when")
    when: dict[str, Any] = raw_when if isinstance(raw_when, dict) else {}
    warnings: list[str] = []

    if not _text(config.get(KEY_SEND_AUTHORIZATION)).startswith(BEARER_PREFIX):
        warnings.append(
            f"'{KEY_SEND_AUTHORIZATION}' is empty or does not start with '{BEARER_PREFIX}'. With refresh enabled "
            f"Courier always sends 'Authorization: {BEARER_PREFIX}<token>', so a value such as 'Basic xyz' is sent "
            "as 'Bearer Basic xyz'."
        )

    has_expires_in_field = bool(_text(parsed.get("expires_in_field")).strip())
    default: Any = parsed.get("expires_in_default")
    has_expires_in_default = _is_int(default) and default > 0
    if when.get("expired") is True and not (has_expires_in_field or has_expires_in_default):
        warnings.append(
            f"'{KEY_CONFIG}.when.expired' is true but neither 'expires_in_field' nor a positive "
            "'expires_in_default' is set. The stored expiry never moves forward and every message triggers a refresh."
        )

    status_codes = when.get("status_codes")
    extra_codes = sorted(
        {code for code in status_codes if _is_int(code) and code not in ALLOWED_STATUS_CODES}
        if isinstance(status_codes, list)
        else set()
    )
    if extra_codes:
        codes = ", ".join(str(code) for code in extra_codes)
        warnings.append(
            f"'{KEY_CONFIG}.when.status_codes' contains {codes} besides 401 and 403. Listing other statuses can "
            "deliver the same message twice."
        )

    expires_in = _text(config.get(KEY_EXPIRES_IN))
    if expires_in.strip() and _is_int64_string(expires_in) and int(expires_in) < MIN_ABSOLUTE_TIMESTAMP:
        warnings.append(
            f"'{KEY_EXPIRES_IN}' ({int(expires_in)}) is below {MIN_ABSOLUTE_TIMESTAMP}, which looks like a duration. "
            "It must be an absolute unix timestamp in seconds."
        )

    return warnings


def overwrite_warning(file_config: Mapping[str, Any], stored_config: Mapping[str, Any]) -> Optional[str]:
    """Update only: the file sets a key that Courier rewrites, on a channel that already has refresh enabled.

    ``file_config`` is the normalized config file. Seeding the initial state while enabling is not a warning, and
    neither is setting a manual token on a channel the same file disables.
    """
    keys = [key for key in COURIER_REWRITTEN_KEYS if key in file_config]
    if not keys:
        return None
    if not is_enabled(stored_config) or not is_enabled({**stored_config, **file_config}):
        return None
    names = ", ".join(f"'{key}'" for key in keys)
    return (
        f"The file sets {names}, which Courier rewrites after each refresh. A stale value overwrites the "
        "refreshed state and can break a rotating refresh-token chain."
    )


# ---------------------------------------------------------------------------------------------------------------
# Display (weni channel get)
# ---------------------------------------------------------------------------------------------------------------


def _mask_url(url: str) -> str:
    """Mask the user info and every query-parameter value. Host, path and parameter names stay visible."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return MASKED_VALUE

    netloc = parts.netloc
    _, separator, host = netloc.rpartition("@")
    if separator:
        netloc = f"{MASKED_VALUE}@{host}"

    query = parts.query
    if query:
        masked_parameters = []
        for parameter in query.split("&"):
            name, equals, _ = parameter.partition("=")
            # A parameter without "=" has no separate name, so the whole piece may be a secret.
            masked_parameters.append(f"{name}={MASKED_VALUE}" if equals else MASKED_VALUE)
        query = "&".join(masked_parameters)

    return urlunsplit((parts.scheme, netloc, parts.path, query, parts.fragment))


def _mask_refresh_object(parsed: Mapping[str, Any]) -> dict[str, Any]:
    masked = dict(parsed)

    if masked.get("body"):
        masked["body"] = MASKED_VALUE

    headers = masked.get("headers")
    if isinstance(headers, dict):
        masked["headers"] = {name: MASKED_VALUE for name in headers}
    elif headers:
        masked["headers"] = MASKED_VALUE

    url = masked.get("url")
    if isinstance(url, str) and url:
        masked["url"] = _mask_url(url)

    return masked


def mask_token_refresh_config(value: Any, show_secrets: bool) -> Any:
    """Render an E2 ``token_refresh_config`` for ``weni channel get``.

    The value is parsed to an object. By default the secret parts are masked: ``body`` (when non-empty), every
    header value, URL user info and every URL query-parameter value. Names, host, path, ``when``, ``method``,
    field names and ``expires_in_default`` stay visible, so the generic marker rule is deliberately not applied.
    An unparsable value renders as ``****`` by default and as written with ``show_secrets``.
    """
    parsed = _loads_object(value) if isinstance(value, str) else value if isinstance(value, dict) else None
    if parsed is None:
        return value if show_secrets else MASKED_VALUE
    return parsed if show_secrets else _mask_refresh_object(parsed)
