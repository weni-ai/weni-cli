# Project Commands

These commands are fundamental for developing and deploying agents, allowing direct interaction with your project on the Weni platform. They help you manage your project workflow, from authentication to project selection and management.

| Command | Description |
|---------|-------------|
| `weni` | Displays the main features and available commands directly in the terminal. |
| `weni --version` | Displays the current version of the Weni CLI installed on your system. |
| `weni init` | Creates an initial setup ready for use and learning with Weni. |
| `weni login` | This is how authentication happens. Use it to authenticate according to your Weni platform account. |
| `weni project list` | Existing projects in your account will be listed using this command. |
| `weni project list --org <org_uuid>` | Lists only projects from the specified organization UUID. |
| `weni project use [project_uuid]` | With this command you can choose a specific project to work with by providing its UUID. |
| `weni project current` | Use this to identify the project identifier you are currently working with. |
| `weni project push [agent_definition_file] [--force-update] [--use-apm] [--remove-apm]` | Deploy/update agents from the definition file. Without APM flags, tool Lambda instrumentation is unchanged. `--use-apm` enables Elastic APM on passive agent tool Lambdas; `--remove-apm` removes it. **Use APM only for observability**—it adds overhead and can degrade Lambda performance; run `--remove-apm` when you no longer need it. Flags apply to passive agents only and affect all tools in the definition. |
| `weni run [agent_definition_file] [agent_key] [tool_key] [-f FILE] [-v]` | Run an agent's test suite locally. For **passive agents (tools)**, pass the `tool_key` and the CLI runs the specified tool. For **active agents**, omit `tool_key` — the CLI auto-detects the type from the definition and runs the preprocessor + rules pipeline. `-f/--file` lets you choose a test file; if omitted the CLI looks for `test_definition.yaml` in the tool folder (passive) or next to the agent definition (active). `-v` enables verbose logs. |
| `weni logs --agent <agent_key> --tool <tool_key> [--start-time ISO8601] [--end-time ISO8601] [--pattern TEXT]` | Fetch tool execution logs. Supports pagination and ISO 8601 date formats (e.g. `2024-01-01T00:00:00`). |
| `weni channel create [channel_definition_file]` | Create a new communication channel from a YAML definition file. Allows you to configure external channels (E2) for your agents. Optional E2 OAuth2 token refresh keys are validated and normalized before the request (`token_refresh_config` is sent as compact JSON); an invalid refresh configuration stops the command with exit code 1. |
| `weni channel get [channel_uuid] [--show-secrets]` | Show channel details and config. Secret config values and `send_authorization` are shown as `****`; for E2 channels `token_refresh_enabled` and `token_refresh_type` are visible and `token_refresh_config` is a nested object with only its secret parts masked. `--show-secrets` shows everything. |
| `weni channel update [channel_uuid] [--name NAME] [--address ADDRESS] [--config-file FILE]` | Update the name, address or config of a channel. Config keys from the file are merged into the stored config. When the file has E2 token refresh keys or `send_authorization`, the stored config is fetched and the merged result is validated; only the file's keys are sent. |
| `weni ticketer create [ticketer_definition_file]` | Create a new generic ticketer from a YAML definition file. Connects your project to an external HTTP-based ticket service. Optional OAuth2 token refresh is stored as string fields in ticketer config (`token_refresh_config` as compact JSON). |
| `weni ticketer list` | List active ticketers in the selected project (UUID, name, type, created on). |
| `weni ticketer get [ticketer_uuid]` | Show ticketer details. Secret config values (`api_token`, `webhook_secret`) are redacted and shown as `***`. |
| `weni ticketer update [ticketer_uuid] [ticketer_definition_file]` | Replace a ticketer's name and config from the same YAML used by create. The UUID is a command argument, not a YAML field. |
| `weni ticketer delete [ticketer_uuid] [--yes]` | Deactivate the ticketer and close open tickets. Prompts for confirmation unless `--yes` is passed. |
| `weni eval init [--plan-dir DIR]` | Create an `agent_evaluation.yml` test plan in the current directory (or in the specified directory). |
| `weni eval run [--filter TESTS] [--plan-dir DIR] [--verbose]` | Run agent evaluations from `agent_evaluation.yml`. Use `--filter` for specific tests, `--verbose` for detailed reasoning. |
