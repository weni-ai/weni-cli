import json

from weni_cli.clients.cli_client import CLIClient
from weni_cli.formatter.formatter import Formatter
from weni_cli.handler import Handler
from weni_cli.spinner import spinner
from weni_cli.store import STORE_PROJECT_UUID_KEY, Store
from weni_cli.validators.channel_token_refresh import (
    KEY_CONFIG,
    KEY_ENABLED,
    KEY_SEND_AUTHORIZATION,
    KEY_TYPE,
    MASKED_VALUE,
    mask_token_refresh_config,
)

SECRET_KEY_MARKERS = ("token", "secret", "password", "key")

# Keys masked by name, at any depth and for every channel type, on top of the marker rule. An explicit set is
# precise: adding an "authorization" marker would also mask unrelated keys of other channel types.
ALWAYS_MASKED_KEYS = frozenset({KEY_SEND_AUTHORIZATION})

E2_CHANNEL_TYPE = "E2"

# E2 keys that the marker rule would mask (they contain "token") but that are not secrets. They are shown as stored.
E2_VISIBLE_KEYS = frozenset({KEY_ENABLED, KEY_TYPE})


def _is_masked_key(key):
    name = str(key).lower()
    return name in ALWAYS_MASKED_KEYS or any(marker in name for marker in SECRET_KEY_MARKERS)


def mask_secrets(value):
    if isinstance(value, dict):
        return {key: MASKED_VALUE if _is_masked_key(key) else mask_secrets(item) for key, item in value.items()}
    if isinstance(value, list):
        return [mask_secrets(item) for item in value]
    return value


def render_e2_config(config, show_secrets):
    """Render the config of an E2 channel with the token refresh display rules.

    ``token_refresh_enabled`` and ``token_refresh_type`` are shown as stored. ``token_refresh_config`` is rendered as a
    nested object with only its secret parts masked (the generic marker rule would mask ``token_field`` and hide the
    field names an operator needs). Every other key follows the usual rules, so ``refresh_token`` and
    ``client_secret`` stay masked and ``expires_in`` and ``client_id`` stay visible.
    """
    rendered = {}
    for key, value in config.items():
        if key == KEY_CONFIG:
            rendered[key] = mask_token_refresh_config(value, show_secrets)
        elif key in E2_VISIBLE_KEYS or show_secrets:
            rendered[key] = value
        else:
            rendered[key] = mask_secrets({key: value})[key]
    return rendered


def render_config(channel_type, config, show_secrets):
    if channel_type == E2_CHANNEL_TYPE and isinstance(config, dict):
        return render_e2_config(config, show_secrets)
    return config if show_secrets else mask_secrets(config)


class ChannelGetHandler(Handler):
    def execute(self, **kwargs):
        channel_uuid = kwargs.get("channel_uuid")
        show_secrets = kwargs.get("show_secrets", False)

        formatter = Formatter()

        if not channel_uuid:
            formatter.print_error_panel("Channel UUID is required")
            return

        store = Store()
        project_uuid = store.get(STORE_PROJECT_UUID_KEY)

        if not project_uuid:
            formatter.print_error_panel("No project selected, please select a project first")
            return

        client = CLIClient()
        with spinner():
            channel = client.get_channel(str(channel_uuid))

        config = render_config(channel.get("channel_type"), channel.get("config") or {}, show_secrets)

        details = [
            f"UUID: {channel.get('uuid', '')}",
            f"Name: {channel.get('name', '')}",
            f"Type: {channel.get('channel_type', '')}",
            f"Address: {channel.get('address') or ''}",
            f"Active: {'yes' if channel.get('is_active') else 'no'}",
            f"Project: {channel.get('org') or ''}",
            "Config:",
            json.dumps(config, indent=2, ensure_ascii=False),
        ]

        formatter.print_success_panel("\n".join(details))
