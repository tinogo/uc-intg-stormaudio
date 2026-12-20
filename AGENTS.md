# Agent instructions

## Build, lint, and run

The project requires Python 3.14+ and `uv`. Install the development dependencies with:

```bash
uv sync --locked
```

Run the same checks as CI (Ruff handles linting, import sorting, and formatting; ty handles type checking):

```bash
uv run ruff check
uv run ruff format --check
uv run ty check
uv run pytest --cov
```

To apply fixes and formatting, use `uv run ruff check --fix` and `uv run ruff format`. For a focused check of one module, pass its path, for example:

```bash
uv run ruff check uc_intg_stormaudio/device.py
uv run ruff format --check uc_intg_stormaudio/device.py
```

Unit tests live in `tests/` and use pytest; run a single test with `uv run pytest tests/test_device.py::test_processor_state`. They cover pure parsing logic (`helpers.py`), response handling in `StormAudioDevice._handle_message`, device commands, and the entities; entity tests live in `tests/entities/`, mirroring the package layout. `uv run pytest --cov` reports branch coverage and fails below the `fail_under` threshold in `[tool.coverage.report]`; pytest runs with strict markers/config, strict xfail, and warnings as errors. `tests/test_architecture.py` enforces module layering and allowed `ucapi`/`ucapi_framework` imports with ArchUnitPython; when adding a module, assign it to a layer in `LAYERS` there (modules in subpackages use their package-relative path, e.g. `entities/sensor`); each layer's allowed package modules are listed in `ALLOWED_DEPENDENCIES` and its allowed third-party packages in `ALLOWED_THIRD_PARTY` (the standard library is always allowed). Mutation testing uses mutmut (`uv run mutmut run`, then `uv run mutmut results`); the mutated modules are configured under `[tool.mutmut]` in `pyproject.toml`, and the results go to the git-ignored `mutants/` folder. For an end-to-end development run, use `docker compose up --remove-orphans --build --watch --pull=always` to start the integration with the Unfolded Circle Core Simulator and the TCP echo server.

Build the PyInstaller driver bundle like CI with `docker build --platform linux/arm64 --target driver --output dist .`. All build and runtime stages share the `debian:bookworm-slim` base, whose glibc must stay compatible with the Remote firmware (glibc 2.38); the separate `uv` stage only supplies the uv binary. uv is pinned in the Dockerfile (`astral/uv` from Docker Hub, which provides the publication dates Dependabot's cooldown needs) and in `.pre-commit-config.yaml`; Dependabot bumps both in one multi-ecosystem PR, and `tests/test_uv_versions.py` fails if the pins differ. `.github/workflows/dependabot-auto-merge.yml` enables squash auto-merge on Dependabot PRs, so they merge once the ruleset's required checks pass.

Run the driver locally with `uv run python3 uc_intg_stormaudio` or `uv run python -m uc_intg_stormaudio`.

## Architecture

- `uc_intg_stormaudio/__init__.py` wires the `ucapi-framework` `BaseIntegrationDriver` to the StormAudio device, entities, persistent config manager, discovery, and setup flow. `__main__.py` is the module entry point.
- `StormAudioSetupFlow` accepts discovered mDNS devices or a manually entered hostname/IP, tests the TCP connection, and creates a `StormAudioConfig`. The framework persists the config, including the discovered source and preset maps.
- `StormAudioDevice` extends `PersistentConnectionDevice`. Its connection is managed by the framework; `StormAudioClient` (`stormaudio.py`) reads newline-delimited TCP responses and sends commands over the device connection (default port 23).
- The device parses protocol responses into `StormAudioDeviceAttributes`, updates persisted source/preset/zone lists, and calls `push_update()`. When the zone list changes, the device asks the driver to register the available entities again, so a zone media player is created for each persisted zone. Media-player, number, remote, select, sensor, switch, and zone media-player entities live in the `entities/` subpackage and subscribe to the device and synchronize their Unfolded Circle API attributes from this shared state.
- Device commands and protocol identifiers are centralized in `device.py` and `const.py`. `simple_commands.py` maps public simple-command identifiers to device methods. `zone.py` implements the commands and simple-command map of a single zone on top of the device's `custom_command`, which keeps the device class below its method limit. `entities/number.py`, `entities/select_entity.py`, `entities/sensor.py`, and `entities/switch.py` use per-type configuration maps to define entity behavior and state projection.

## Repository conventions

- Follow `docs/code_guidelines.md` and the Ruff-enforced style (configured under `[tool.ruff]` in `pyproject.toml`): double-quoted strings, Ruff's line length, import ordering checked by Ruff's isort rules, and type annotations on all function parameters and return values (enforced by the `ANN` rules). The enabled rule sets are listed under `[tool.ruff.lint]`. Format with `uv run ruff format`.
- Use `StormAudioDeviceAttributes` as the shared source of current device state. When adding a protocol response, update that state in the response handler and push an update so subscribed entities stay synchronized.
- Keep the layering enforced by `tests/test_architecture.py`: the foundation modules (`const`, `config`, `device_attributes`, `helpers`) depend at most on `const`; `stormaudio.py` depends on no package module; `device.py` never imports entities, setup, or discovery; entities never import each other, `stormaudio.py`, setup, or discovery; `discover.py` never imports setup; `simple_commands.py` and `zone.py` only import the foundation modules and the device; only `__main__.py` imports the composition root (`__init__.py`), and it imports nothing else. Only the entities and setup may import `ucapi`; the foundation modules, `stormaudio.py`, `simple_commands.py`, and `zone.py` import no third-party packages. Network modules (`socket`, `ssl`, …) are only used in `stormaudio.py` and `discover.py`, only `stormaudio.py` calls `asyncio.open_connection`, and `Entity` subclasses live only in the `entities/` subpackage, one per entity module. Modules stay below 800 lines of code and 20 imports, classes below 100 methods.
- When adding a select, sensor, or switch type, extend its `StrEnum` and corresponding configuration map; entity construction is already registered for every enum member in `__init__.py`.
- When adding or removing a dependency, use `uv add` or `uv remove` and commit the updated `uv.lock`. Docker images install dependencies from `pyproject.toml` and `uv.lock`.
- Keep integration metadata in `driver.json` aligned with changes that affect the published driver or supported API.
- Pull request titles and commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/) (`<type>(<optional scope>): <lowercase description>`, e.g. `feat: add a select entity for the Dolby mode`, `test: …`, `docs: …`, `chore(deps): …`). PRs are squash-merged and release-please derives versions and the changelog from the titles.
