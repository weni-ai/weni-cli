from weni_cli.clients.cli_client import CLIClient, RequestError
from weni_cli.formatter.formatter import Formatter
from weni_cli.handler import Handler
from weni_cli.spinner import spinner
from weni_cli.store import STORE_PROJECT_UUID_KEY, Store
from weni_cli.validators.channel_definition import load_yaml_file
from weni_cli.validators.channel_token_refresh import (
    UPDATE_FILE_ERROR_FORMAT,
    UPDATE_MERGED_ERROR_FORMAT,
    collect_warnings,
    has_refresh_related_key,
    is_configured,
    normalize_refresh_keys,
    overwrite_warning,
    validate_effective_config,
)

E2_CHANNEL_TYPE = "E2"


class ChannelUpdateHandler(Handler):
    def execute(self, **kwargs):
        channel_uuid = kwargs.get("channel_uuid")
        name = kwargs.get("name")
        address = kwargs.get("address")
        config_file = kwargs.get("config_file")

        formatter = Formatter()

        if not channel_uuid:
            formatter.print_error_panel("Channel UUID is required")
            return

        if name is None and address is None and not config_file:
            formatter.print_error_panel("Provide at least one of --name, --address or --config-file")
            return

        store = Store()
        project_uuid = store.get(STORE_PROJECT_UUID_KEY)

        if not project_uuid:
            formatter.print_error_panel("No project selected, please select a project first")
            return

        config = None
        if config_file:
            config, error = load_yaml_file(config_file)
            if error:
                formatter.print_error_panel(f"Could not read config file: {error}")
                return
            if not isinstance(config, dict) or not config:
                formatter.print_error_panel("Config file must contain a non-empty key/value mapping")
                return

        client = CLIClient()

        # The channel is fetched only when the file carries a refresh-related key, so every other update makes
        # exactly the request it made before.
        if config is not None and has_refresh_related_key(config):
            config, warnings = self._validate_token_refresh(client, formatter, str(channel_uuid), config)
            if warnings:
                formatter.print_warning_panel("\n".join(f"- {warning}" for warning in warnings))

        with spinner():
            response = client.update_channel(str(channel_uuid), name=name, address=address, config=config)

        details = []
        if isinstance(response, dict):
            if response.get("name"):
                details.append(f"Name: {response['name']}")
            if response.get("uuid"):
                details.append(f"UUID: {response['uuid']}")

        if details:
            formatter.print_success_panel("Channel updated successfully\n" + "\n".join(details))
        else:
            formatter.print_success_panel("Channel updated successfully")

    def _validate_token_refresh(self, client, formatter, channel_uuid, config):
        """Validate the file's refresh keys against the stored channel config.

        Layer 1 normalizes what the file supplies. Layer 2 validates the stored config overlaid with the file, which
        is what the channel will look like after the backend merges the PATCH. The PATCH itself carries only the
        file's keys: sending the merged config would overwrite values Courier rewrites after each refresh.

        A failure prints an error panel and exits with code 1 before any PATCH. ``SystemExit`` is used because
        ``cli.py`` swallows ``Exception`` and would exit with 0.

        Returns:
            (config to send, warnings to show before the PATCH).
        """
        try:
            with spinner():
                channel = client.get_channel(channel_uuid)
        except RequestError as request_error:
            formatter.print_error_panel(request_error.message)
            raise SystemExit(1)

        channel = channel if isinstance(channel, dict) else {}
        if channel.get("channel_type") != E2_CHANNEL_TYPE:
            return config, []

        # A stored config that is not a mapping is treated as empty.
        stored = channel.get("config") if isinstance(channel.get("config"), dict) else {}
        if not is_configured({**stored, **config}):
            return config, []

        normalized, error = normalize_refresh_keys(config, UPDATE_FILE_ERROR_FORMAT)
        if normalized is None:
            formatter.print_error_panel(error)
            raise SystemExit(1)

        merged = {**stored, **normalized}
        error = validate_effective_config(merged, UPDATE_MERGED_ERROR_FORMAT)
        if error:
            formatter.print_error_panel(error)
            raise SystemExit(1)

        warnings = collect_warnings(merged)
        overwrite = overwrite_warning(normalized, stored)
        if overwrite:
            warnings.append(overwrite)

        return normalized, warnings
