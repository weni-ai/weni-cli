# Changelog

## [3.12.0] - 2026-12-23

### Added

- A tool of a passive agent can declare `vpc_profile: <name>` to run in a VPC profile, or `vpc_profile: null` to leave it; the value is validated and sent by `weni run` and `weni project push` ([#188](https://github.com/weni-ai/weni-cli/pull/188))
- `vpc_profile` is refused before any request on a passive agent and anywhere in an active agent, with a message that says where it belongs ([#188](https://github.com/weni-ai/weni-cli/pull/188))
- Document `vpc_profile` in the tools, active agents and tool run guides ([#188](https://github.com/weni-ai/weni-cli/pull/188))

### Changed

- A failed `weni run` prints the cause sent by the server on an `Error:` line, before the request id ([#188](https://github.com/weni-ai/weni-cli/pull/188))
- Validator and push errors print the profile name pattern whole instead of dropping `[a-z]` as rich markup ([#188](https://github.com/weni-ai/weni-cli/pull/188))

## [3.11.0] - 2026-12-01

### Added

- Support the E2 OAuth2 token refresh keys in channels external v2
- `create` and `update --config-file` validate and normalize the token refresh keys before sending, and print non-blocking warnings for risky values
- `get` shows the token refresh settings of E2 channels, with secrets masked
- Document the feature in the channel user guide and add `weni channel get` and `weni channel update` to the commands glossary

### Changed

- `get` masks `send_authorization` for every channel type; `--show-secrets` shows it again
- `get --show-secrets` shows an E2 `token_refresh_config` as a nested object instead of a string

## [3.10.1] - 2026-11-06

### Added

- Bumping Toolkit to version 2.10.1, and CLI to version 3.10.1 ([#184](https://github.com/weni-ai/weni-cli/pull/184)
[**@marcellhenrique**](https://github.com/marcellhenrique))

## [3.10.0] - 2026-10-27

### Added

- Add `weni channel list`, `get`, `update`, and `delete` to manage channels in the selected project ([#183](https://github.com/weni-ai/weni-cli/pull/183)) ([**@marcellhenrique**](https://github.com/marcellhenrique))
- `list` prints channels with UUID, name, type, address, and active status, and can filter by type or hide the WhatsApp demo channel
- `get` shows channel details and config; values whose keys contain `token`, `secret`, `password`, or `key` are displayed as `****` unless `--show-secrets` is passed
- `update` changes the name, address, or config; config keys from a YAML or JSON file are merged into the stored config
- `delete` deactivates the channel, asking for confirmation unless `--yes` is passed

## [3.9.0] - 2026-10-16

### Added

- Add `weni ticketer list`, `get`, `update`, and `delete` to manage generic ticketers in the selected project ([#180](https://github.com/weni-ai/weni-cli/pull/180)) ([**@rasoro**](https://github.com/rasoro))
- `list` prints active ticketers with UUID, name, type, and created on
- `get` shows ticketer details; `api_token` and `webhook_secret` are displayed as `***`
- `update` replaces the ticketer name and config from the same YAML used by create, filling an empty `config.project_uuid` with the selected project
- `delete` deactivates the ticketer and closes open tickets, asking for confirmation unless `--yes` is passed
- Document the commands in the ticketer user guide and commands glossary

## [3.8.8] - 2026-10-13

### Removed

- Revert the 3.8.7 release, including the VTEX proxy documentation and the `weni-agents-toolkit` 2.9.0 / 2.10.0 bumps. The CLI depends on `weni-agents-toolkit` 2.8.2 again. ([#182](https://github.com/weni-ai/weni-cli/pull/182) ([**@marcellhenrique**](https://github.com/marcellhenrique))

## [3.8.6] - 2026-08-14

### Added

- Bumping Toolkit to version 2.8.2 and CLI to version 3.8.6 ([#175](https://github.com/weni-ai/weni-cli/pull/175) ([**@marcellhenrique**](https://github.com/marcellhenrique))

## [3.8.5] - 2026-08-03

### Added

- Bumping Toolkit to version 2.8.1 and CLI to version 3.8.5 ([#174](https://github.com/weni-ai/weni-cli/pull/174) ([**@marcellhenrique**](https://github.com/marcellhenrique))

## [3.8.4] - 2026-07-28

### Added

- Support optional payload/response templates and extra routing/history fields in generic ticketer definitions ([#172](https://github.com/weni-ai/weni-cli/pull/172)) ([**@rasoro**](https://github.com/rasoro))
- Document ticketer template fields, history modes, and route overrides in the user guide

## [3.8.3] - 2026-07-14

### Fixed

- Accept any 2xx HTTP status code in CLIClient instead of only 200, so accept endpoints that return 201 succeed ([#171](https://github.com/weni-ai/weni-cli/pull/171)) ([**@rasoro**](https://github.com/rasoro))

## [3.8.2] - 2026-07-13

### Fixed

- Fixing broadcasts and contacts docs ([#157](https://github.com/weni-ai/weni-cli/pull/170)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.8.1] - 2026-07-13

### Added

- Update version to 3.8.1 and update weni-agents-toolkit to 2.8.0 by adding flows client and contacts integration, and tool refactoring([#157](https://github.com/weni-ai/weni-cli/pull/169)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))


## [3.8.0] - 2026-07-09

### Added

- Add `weni ticketer create` command to register generic ticketers from a YAML definition file ([#167](https://github.com/weni-ai/weni-cli/pull/167)) ([**@rasoro**](https://github.com/rasoro))
- Validate ticketer definition schema and auto-fill project UUID from the selected project
- Document ticketer management and generic ticketer HTTP contract in user guide

## [3.7.2] - 2026-07-01

### Added

- Add `--use-apm` and `--remove-apm` flags to `weni project push` for controlling Elastic APM instrumentation on passive agent tool lambdas
- Document APM flags and observability warning in user guide and passive agents docs
- Show CLI warning after successful push with `--use-apm` about performance impact and `--remove-apm` when done

## [3.7.1] - 2026-06-01

### Added

- Validate `source.entrypoint` (module file and class existence) and run agent definition schema validation in `weni run` to prevent execution errors ([#160](https://github.com/weni-ai/weni-cli/pull/160)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.7.0] - 2026-05-27

### Added

- Extend `weni run` to support active agents (PreProcessor + Rules) ([#155](https://github.com/weni-ai/weni-cli/pull/155)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.6.10] - 2026-05-20

### Added

- Update weni-agenteval version to 1.1.0 ([#159](https://github.com/weni-ai/weni-cli/pull/159)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.6.9] - 2026-05-14

### Added

- Adding WhatsAppCarousel docs ([#154](https://github.com/weni-ai/weni-cli/pull/158)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.8] - 2026-05-12

### Added

- Change log class from standard to infrequent access ([#154](https://github.com/weni-ai/weni-cli/pull/154)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.6.7] - 2026-05-08

### Added

- Update version to 3.6.7([#157](https://github.com/weni-ai/weni-cli/pull/157)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

- Update weni-agents-toolkit to 2.6.3 and adding cursor skill docs([#156](https://github.com/weni-ai/weni-cli/pull/156)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.6] - 2026-04-15

### Added

- Fixed string text formatter in terminal rich responses ([#153](https://github.com/weni-ai/weni-cli/pull/153)) ([**@MatheusLeall**](https://github.com/MatheusLeall))
- Updated broadcast documentation ([#153](https://github.com/weni-ai/weni-cli/pull/153)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.5] - 2026-04-14

### Added

- Update weni-agents-toolkit to 2.6.2 ([#140](https://github.com/weni-ai/weni-cli/pull/152)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.4] - 2026-04-09

### Added

- Fix exception in rich when agents responses with tags in test evaluation ([#149](https://github.com/weni-ai/weni-cli/pull/149)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.6.3] - 2026-04-02

### Added

- Update weni-agents-toolkit to 2.6.1 ([#140](https://github.com/weni-ai/weni-cli/pull/151)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.2] - 2026-04-02

### Added

- Update weni-agents-toolkit to 2.6.0 ([#140](https://github.com/weni-ai/weni-cli/pull/147)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.6.1] - 2026-03-31

### Added

- Improve agents evaluation file definition and execution process ([#146](https://github.com/weni-ai/weni-cli/pull/146)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.6.0] - 2026-03-30

### Added

- Add weni agents evaluation integration ([#144](https://github.com/weni-ai/weni-cli/pull/144)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.5.6] - 2026-03-25

### Added

- Update weni-agents-toolkit to 2.5.1 ([#140](https://github.com/weni-ai/weni-cli/pull/142)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.5.5] - 2026-03-25

### Added

- Update weni-agents-toolkit to 2.5.0 ([#140](https://github.com/weni-ai/weni-cli/pull/141)) ([**@MarcellHenrique**](https://github.com/marcellhenrique))

## [3.5.4] - 2026-03-18

### Added

- Update weni-agents-toolkit to 2.4.2 ([#140](https://github.com/weni-ai/weni-cli/pull/140)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.5.3] - 2026-03-18

### Added

- Update weni-agents-toolkit to 2.4.1 ([#139](https://github.com/weni-ai/weni-cli/pull/139)) ([**@MatheusLeall**](https://github.com/MatheusLeall))

## [3.5.2] - 2026-01-22

### Added

- Update weni-agents-toolkit to 2.3.3 ([#137](https://github.com/weni-ai/weni-cli/pull/137)) ([**@lucaslinhares**](https://github.com/lucaslinhares))
- feat: Add constants ([#130](https://github.com/weni-ai/weni-cli/pull/130)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.5.1] - 2026-01-22

### Added

- fix: create channel ([#136](https://github.com/weni-ai/weni-cli/pull/136)) ([**@rasoro**](https://github.com/rasoro))

## [3.5.0] - 2025-12-19

### Added

- External v2 Channel definition and creation ([#129](https://github.com/weni-ai/weni-cli/pull/129)) ([**@rasoro**](https://github.com/rasoro))

## [3.4.5] - 2025-09-29

### Added

- Change max tool description length to 200 ([#127](https://github.com/weni-ai/weni-cli/pull/127)) ([**@lucaslinhares**](https://github.com/lucaslinhares))
- Update weni-agents-toolkit to 2.3.2 ([#126](https://github.com/weni-ai/weni-cli/pull/126)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.4.4] - 2025-08-25

### Added

- fix: Update JSON serialization to ensure proper character encoding ([#124](https://github.com/weni-ai/weni-cli/pull/124)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [3.4.3] - 2025-08-01

### Added

- Add example as required field in active definition ([#123](https://github.com/weni-ai/weni-cli/pull/123)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.4.2] - 2025-07-25

### Added

- Update weni-agents-toolkit to version 2.3.1 ([#122](https://github.com/weni-ai/weni-cli/pull/122)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.4.1] - 2025-07-14

### Added

- Update weni-agents-toolkit to version 2.3.0 ([#120](https://github.com/weni-ai/weni-cli/pull/120)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.4.0] - 2025-06-26

### Added

- Fix: send preprocessor example and rename to pre_processing ([#117](https://github.com/weni-ai/weni-cli/pull/117)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Add validation when user not allowed to push ([#116](https://github.com/weni-ai/weni-cli/pull/116)) ([**@lucaslinhares**](https://github.com/lucaslinhares))
- Add validation to length in description tool ([#115](https://github.com/weni-ai/weni-cli/pull/115)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.3.2] - 2025-05-30

## Added

- Improve errors messages in test definition ([#111](https://github.com/weni-ai/weni-cli/pull/111)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.3.1] - 2025-05-28

### Added

- Update weni-agents-toolkit to version 2.2.1 ([#110](https://github.com/weni-ai/weni-cli/pull/110)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [3.3.0] - 2025-05-27

### Added

- Update Flask to version 3.1.1 in pyproject.toml ([#108](https://github.com/weni-ai/weni-cli/pull/108)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Update weni-agents-toolkit to version 2.2.0 ([#107](https://github.com/weni-ai/weni-cli/pull/107)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Update message when user get a 401 error ([#106](https://github.com/weni-ai/weni-cli/pull/106)) ([**@lucaslinhares**](https://github.com/lucaslinhares))
- Validation to avoid whitespaces in template name ([#105](https://github.com/weni-ai/weni-cli/pull/105)) ([**@lucaslinhares**](https://github.com/lucaslinhares))
- Validation to language in active agent definition ([#104](https://github.com/weni-ai/weni-cli/pull/104)) ([**@lucaslinhares**](https://github.com/lucaslinhares))

## [3.2.0] - 2025-05-20

### Added

- Feat: Add push for active agents ([#100](https://github.com/weni-ai/weni-cli/pull/100)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- add validation for active agents ([#99](https://github.com/weni-ai/weni-cli/pull/99)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [3.1.1] - 2025-05-08

### Added

- Refactor log retrieval CLI command ([#98](https://github.com/weni-ai/weni-cli/pull/98)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [3.1.0] - 2025-05-05

### Added

- Agent tool logs visualization ([#96](https://github.com/weni-ai/weni-cli/pull/96)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [3.0.0] - 2025-04-23

### Added

- Update YAML structure for API key credentials in documentation ([#94](https://github.com/weni-ai/weni-cli/pull/94)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor credential definitions in documentation for consistency ([#93](https://github.com/weni-ai/weni-cli/pull/93)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Update weni-agents-toolkit version to 2.0.0 in poetry.lock and pyproject.toml ([#92](https://github.com/weni-ai/weni-cli/pull/92)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor documentation and codebase to transition from 'skills' to 'tools' ([#91](https://github.com/weni-ai/weni-cli/pull/91)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor CLIClient and related handlers to use 'tool_key' and 'agent_key' terminology ([#90](https://github.com/weni-ai/weni-cli/pull/90)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor agent definition to replace 'skills' with 'tools' ([#89](https://github.com/weni-ai/weni-cli/pull/89)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.2.1] - 2025-04-10

### Added

- Add component validation to agent definition schema ([#86](https://github.com/weni-ai/weni-cli/pull/86)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat/enhance definition validation ([#85](https://github.com/weni-ai/weni-cli/pull/85)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor ProjectPushHandler and improve error handling in skill folder creation ([#84](https://github.com/weni-ai/weni-cli/pull/84)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Enhance error handling in RunHandler and definition validation ([#83](https://github.com/weni-ai/weni-cli/pull/83)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: Add mypy ([#82](https://github.com/weni-ai/weni-cli/pull/82)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.2.0] - 2025-03-27

### Added

- feat: update toolkit version to 1.0.0 ([#79](https://github.com/weni-ai/weni-cli/pull/79)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Add CLI version retrieval and include it in request headers ([#78](https://github.com/weni-ai/weni-cli/pull/78)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: Remove old build method and update dependencies ([#77](https://github.com/weni-ai/weni-cli/pull/77)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Add version flag to CLI and implement version printing utility ([#76](https://github.com/weni-ai/weni-cli/pull/76)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- add more agents examples and warnings for yaml elements ([#75](https://github.com/weni-ai/weni-cli/pull/75)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- remove weni version command ([#74](https://github.com/weni-ai/weni-cli/pull/74)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- add run content and glosary att ([#73](https://github.com/weni-ai/weni-cli/pull/73)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- Hotfix/new skills doc ([#72](https://github.com/weni-ai/weni-cli/pull/72)) ([**@johncordeiro**](https://github.com/johncordeiro))

## [2.1.0] - 2025-03-14

### Added

- Docs/content reformulation ([#70](https://github.com/weni-ai/weni-cli/pull/70)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- Feat: Add WeniClient tests ([#61](https://github.com/weni-ai/weni-cli/pull/61)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- test: add tests for handling unhandled exceptions in CLI commands ([#63](https://github.com/weni-ai/weni-cli/pull/63)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- test: enhance exception handling tests for directory and file operations in CLI commands ([#64](https://github.com/weni-ai/weni-cli/pull/64)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- test: add unit tests for Store class ([#65](https://github.com/weni-ai/weni-cli/pull/65)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- feat: add formatter module for CLI ([#66](https://github.com/weni-ai/weni-cli/pull/66)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- feat: implement project permission check in CLIClient and integrate with ProjectUseHandler ([#67](https://github.com/weni-ai/weni-cli/pull/67)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- feat: add agent definition schema validation ([#68](https://github.com/weni-ai/weni-cli/pull/68)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- feat: definition validator tests ([#69](https://github.com/weni-ai/weni-cli/pull/69)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

### Changed

- Refactor: CLI client ([#62](https://github.com/weni-ai/weni-cli/pull/62)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.0.4] - 2025-03-11

### Added

- refactor: update agent definition YAML template with dynamic test path ([#58](https://github.com/weni-ai/weni-cli/pull/58)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- test: add test suite for skill packager module ([#57](https://github.com/weni-ai/weni-cli/pull/57)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: Add run command tests ([#56](https://github.com/weni-ai/weni-cli/pull/56)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))


## [2.0.3] - 2025-03-08

### Changed

- fix: conditionally render test result panels only when logs exist ([#54](https://github.com/weni-ai/weni-cli/pull/54)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.0.2] - 2025-03-08

### Changed

- refactor: improve log rendering and verbose output handling ([#52](https://github.com/weni-ai/weni-cli/pull/52)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.0.1] - 2025-03-08

### Changed

- refactor: improve parameter validation type checking ([#50](https://github.com/weni-ai/weni-cli/pull/50)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [2.0.0] - 2025-03-08

### Added

- Feat: update init command with CEP agent and address skill ([#48](https://github.com/weni-ai/weni-cli/pull/48)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor: simplify skill source path retrieval ([#47](https://github.com/weni-ai/weni-cli/pull/47)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Refactor: simplify log formatting in run command ([#46](https://github.com/weni-ai/weni-cli/pull/46)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: update run command to use agent and skill keys ([#45](https://github.com/weni-ai/weni-cli/pull/45)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: add project UUID header to CLI client requests ([#44](https://github.com/weni-ai/weni-cli/pull/44)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: integrate rich-click for enhanced CLI help and formatting ([#43](https://github.com/weni-ai/weni-cli/pull/43)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: add run command for testing agent skills ([#42](https://github.com/weni-ai/weni-cli/pull/42)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: implement custom spinner with enhanced functionality ([#41](https://github.com/weni-ai/weni-cli/pull/41)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: add validators module for definition parsing and validation ([#40](https://github.com/weni-ai/weni-cli/pull/40)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: add skill packaging utility for creating zip archives ([#39](https://github.com/weni-ai/weni-cli/pull/39)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Feat: Use CLI Backend instead of Nexus ([#38](https://github.com/weni-ai/weni-cli/pull/38)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Update authentication.md ([#37](https://github.com/weni-ai/weni-cli/pull/37)) ([**@johncordeiro**](https://github.com/johncordeiro))
- Content adjustments ([#36](https://github.com/weni-ai/weni-cli/pull/36)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- Design, structure and content update ([#35](https://github.com/weni-ai/weni-cli/pull/35)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))

## [1.0.1] - 2025-02-07

### Changed

- Improved dependencies ([#32](https://github.com/weni-ai/weni-cli/pull/32)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

### Added

- Add CI and CD workflows ([#33](https://github.com/weni-ai/weni-cli/pull/33)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [1.0.0] - 2025-02-03

### Changed

- Update documentation with skill folder structure ([#29](https://github.com/weni-ai/weni-cli/pull/29)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Make project push use the new agent skill folder structure ([#28](https://github.com/weni-ai/weni-cli/pull/28)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

### Added

- New folder structure tests ([#30](https://github.com/weni-ai/weni-cli/pull/30)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Add skill parameters validation ([#27](https://github.com/weni-ai/weni-cli/pull/27)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.2.0] - 2025-01-22

### Added

- Unit tests to current and use commands ([#24](https://github.com/weni-ai/weni-cli/pull/24)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Unit tests to init command ([#23](https://github.com/weni-ai/weni-cli/pull/23)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Unit tests to project push ([#22](https://github.com/weni-ai/weni-cli/pull/22)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Unit tests to project list ([#21](https://github.com/weni-ai/weni-cli/pull/21)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Documentation with mkdocs ([#20](https://github.com/weni-ai/weni-cli/pull/20)) ([**@hugocarvalhopc**](https://github.com/hugocarvalhopc))
- Unit tests to login command ([#19](https://github.com/weni-ai/weni-cli/pull/19)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))
- Init command ([#18](https://github.com/weni-ai/weni-cli/pull/18)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.9] - 2025-01-15

### Added

- Project list pagination ([#17](https://github.com/weni-ai/weni-cli/pull/17)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.8] - 2025-01-10

### Changed

- Use default port ([#16](https://github.com/weni-ai/weni-cli/pull/16)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.7] - 2025-01-10

### Changed

- Default port to allow windows ([#15](https://github.com/weni-ai/weni-cli/pull/15)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.6] - 2025-01-10

### Added

- README.md ([#12](https://github.com/weni-ai/weni-cli/pull/12)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

### Changed 

- Use threads instead of processes ([#13](https://github.com/weni-ai/weni-cli/pull/13)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.5] - 2025-01-10

### Removed

- Windows subprocess fix ([#10](https://github.com/weni-ai/weni-cli/pull/10)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.4] - 2025-01-10

### Fixed

- Incorrect echo format ([#9](https://github.com/weni-ai/weni-cli/pull/9)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.3] - 2025-01-10

### Added

- Skill parameters and description ([#8](https://github.com/weni-ai/weni-cli/pull/8)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.2] - 2025-01-09

### Fixed

- Windows subprocess start requirements ([#7](https://github.com/weni-ai/weni-cli/pull/7)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.1] - 2025-01-08

### Fixed

- Setuptools config  ([#6](https://github.com/weni-ai/weni-cli/pull/6)) ([**@paulobernardoaf**](https://github.com/paulobernardoaf))

## [0.1.0] - 2025-01-08

🌱 Initial release.