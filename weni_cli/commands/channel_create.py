from weni_cli.clients.cli_client import CLIClient
from weni_cli.formatter.formatter import Formatter
from weni_cli.handler import Handler
from weni_cli.store import STORE_PROJECT_UUID_KEY, Store
from weni_cli.validators.channel_definition import load_channel_definition
from weni_cli.validators.channel_token_refresh import (
    collect_warnings,
    create_error_format,
    is_configured,
    normalize_refresh_keys,
    validate_effective_config,
)

E2_CHANNEL_TYPE = "E2"


class ChannelCreateHandler(Handler):
    def execute(self, **kwargs):
        channel_definition_path = kwargs.get("channel_definition")

        formatter = Formatter()

        if not channel_definition_path:
            formatter.print_error_panel("Channel definition path is required")
            return

        store = Store()
        project_uuid = store.get(STORE_PROJECT_UUID_KEY)

        if not project_uuid:
            formatter.print_error_panel("No project selected, please select a project first")
            return

        channel_data, error = load_channel_definition(channel_definition_path)
        if error:
            formatter.print_error_panel(error)
            return

        warnings = self._prepare_token_refresh(formatter, channel_data)
        if warnings:
            formatter.print_warning_panel("\n".join(f"- {warning}" for warning in warnings))

        client = CLIClient()
        response = client.create_channel(project_uuid, channel_data)

        channel_name = response.get("name") if isinstance(response, dict) else None
        channel_uuid = response.get("uuid") if isinstance(response, dict) else None

        details = []
        if channel_name:
            details.append(f"Name: {channel_name}")
        if channel_uuid:
            details.append(f"UUID: {channel_uuid}")

        if details:
            formatter.print_success_panel("Channel created successfully\n" + "\n".join(details))
        else:
            formatter.print_success_panel("Channel created successfully")

    def _prepare_token_refresh(self, formatter, channel_data):
        """Validate and normalize the E2 token refresh keys of the channel that will be created.

        Only ``channels[0]`` is checked because ``CLIClient.create_channel`` sends only that entry. Any other shape
        goes through untouched, exactly as before. On a validation error the command exits with code 1 before any
        request is made: ``SystemExit`` is used because ``cli.py`` swallows ``Exception`` and would exit with 0.

        Returns:
            The warnings to show before the request (empty when there are none).
        """
        channels = channel_data.get("channels") if isinstance(channel_data, dict) else None
        if not isinstance(channels, list) or not channels:
            return []

        channel = channels[0]
        if not isinstance(channel, dict) or channel.get("channel_type") != E2_CHANNEL_TYPE:
            return []

        config = channel.get("config")
        if not isinstance(config, dict) or not is_configured(config):
            return []

        error_format = create_error_format(0)

        normalized, error = normalize_refresh_keys(config, error_format)
        if normalized is None:
            formatter.print_error_panel(error)
            raise SystemExit(1)

        error = validate_effective_config(normalized, error_format)
        if error:
            formatter.print_error_panel(error)
            raise SystemExit(1)

        channel["config"] = normalized
        return collect_warnings(normalized)
