from typing import Optional
import rich_click as click
from rich.markup import escape

from weni_cli.formatter.formatter import Formatter
from weni_cli.clients.cli_client import CLIClient
from weni_cli.handler import Handler
from weni_cli.packager.loader import (
    load_preprocessing_folder as _load_preprocessing_folder,
    load_rules_folders as _load_rules_folders,
    load_tools_folders as _load_tools_folders,
)
from weni_cli.store import STORE_PROJECT_UUID_KEY, Store
from weni_cli.validators.agent_definition import (
    format_definition,
    load_agent_definition,
    validate_agent_definition_schema,
    validate_active_agent_definition_schema,
)

CONTACT_FIELD_NAME_REGEX = r"^[a-z][a-z0-9_]*$"

APM_OBSERVABILITY_WARNING = (
    "Use Elastic APM instrumentation only for observability—for example, while debugging or "
    "investigating an issue. APM adds Lambda layers and environment variables that increase cold "
    "start time and runtime overhead.\n\n"
    "When you no longer need it, disable instrumentation with:\n"
    "  weni project push <definition> --remove-apm"
)


class ProjectPushHandler(Handler):
    def execute(self, **kwargs):
        force_update = self.load_param(kwargs, "force_update", False)
        use_apm = self.load_param(kwargs, "use_apm", False)
        remove_apm = self.load_param(kwargs, "remove_apm", False)
        definition_path = self.load_param(kwargs, "definition", None, True)

        if use_apm and remove_apm:
            formatter = Formatter()
            formatter.print_error_panel(
                "Cannot use --use-apm and --remove-apm together. Choose one option.",
                title="Invalid APM options",
            )
            return

        apm_instrumentation = None
        if use_apm:
            apm_instrumentation = "enabled"
        elif remove_apm:
            apm_instrumentation = "disabled"

        store = Store()
        project_uuid = store.get(STORE_PROJECT_UUID_KEY)

        formatter = Formatter()

        if not project_uuid:
            formatter.print_error_panel("No project selected, please select a project first")
            return

        definition_data, error = load_agent_definition(definition_path)
        if error:
            formatter.print_error_panel(
                f"Invalid agent definition YAML file format, error:\n{error}", title="Failed to load definition file"
            )
            return

        agent_type = "passive"
        try:
            agents = definition_data.get("agents", {})
            if agents:
                agent = list(agents.values())[0]
                if agent.get("rules"):
                    agent_type = "active"
        except Exception as e:
            formatter.print_error_panel(
                f"Invalid agent definition data format, error:\n{e}", title="Failed to identify agent type"
            )
            return

        if agent_type == "passive":
            self.push_passive_agent(force_update, project_uuid, definition_data, apm_instrumentation)
        elif agent_type == "active":
            self.push_active_agent(force_update, project_uuid, definition_data, apm_instrumentation)

    def push_passive_agent(self, force_update, project_uuid, definition, apm_instrumentation=None):
        formatter = Formatter()
        error = validate_agent_definition_schema(definition)
        if error:
            formatter.print_error_panel(
                f"Invalid agent definition YAML file format, error:\n{escape(error)}",
                title="Failed to load definition file",
            )
            return

        tools_folders_map, error = self.load_tools_folders(definition)
        if error:
            formatter.print_error_panel(error)
            return

        definition = format_definition(definition)
        self.push_definition(force_update, "passive", project_uuid, definition, tools_folders_map, apm_instrumentation)

    def push_active_agent(self, force_update, project_uuid, definition, apm_instrumentation=None):
        formatter = Formatter()
        error = validate_active_agent_definition_schema(definition)
        if error:
            formatter.print_error_panel(
                f"Invalid agent definition YAML file format, error:\n{escape(error)}",
                title="Failed to load definition file",
            )
            return
        rules_folders_map, error = self.load_rules_folders(definition)
        if error:
            formatter.print_error_panel(error)
            return

        preprocessing_folders_map, error = self.load_preprocessing_folder(definition)
        if error:
            formatter.print_error_panel(error)
            return

        # merge rules_folders_map and preprocessing_folders_map
        rules_folders_map.update(preprocessing_folders_map)
        resources_folders_map = rules_folders_map
        definition = format_definition(definition)
        self.push_definition(force_update, "active", project_uuid, definition, resources_folders_map, None)

    def load_param(self, params, key, default=None, required=False):
        value = params.get(key, default)
        if required and not value:
            raise Exception(f"Missing required parameter {key}")
        return value

    def load_tools_folders(self, definition) -> tuple[Optional[dict], Optional[str]]:
        return _load_tools_folders(definition)

    def load_rules_folders(self, definition) -> tuple[Optional[dict], Optional[str]]:
        return _load_rules_folders(definition)

    def load_preprocessing_folder(self, definition) -> tuple[Optional[dict], Optional[str]]:
        return _load_preprocessing_folder(definition)

    def push_definition(
        self, force_update, agent_type, project_uuid, definition, resources_folder_map, apm_instrumentation=None
    ):
        client = CLIClient()
        formatter = Formatter()

        try:
            client.push_agents(
                project_uuid, definition, resources_folder_map, agent_type, apm_instrumentation=apm_instrumentation
            )
        except Exception as e:
            formatter.print_error_panel(f"Failed to push definition: {escape(str(e))}")
        else:
            click.echo("Definition pushed successfully")
            if apm_instrumentation == "enabled":
                formatter.print_warning_panel(APM_OBSERVABILITY_WARNING, title="APM instrumentation enabled")
