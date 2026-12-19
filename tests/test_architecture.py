"""Architecture rules for the integration package, checked with ArchUnitPython."""

import re
from pathlib import Path

import pytest
from archunitpython import assert_passes, metrics, project_files
from archunitpython.files.fluentapi.files import FilesShouldCondition

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "uc_intg_stormaudio"

FOUNDATION = ("const", "config", "device_attributes", "helpers")
TRANSPORT = ("stormaudio",)
DEVICE = ("device",)
ENTITIES = tuple(
    f"entities/{name}"
    for name in (
        "__init__",
        "media_player",
        "number",
        "remote",
        "select_entity",
        "sensor",
        "switch",
    )
)
SETUP = ("setup", "discover")
COMPOSITION = ("__init__", "__main__", "simple_commands")
ALL_MODULES = FOUNDATION + TRANSPORT + DEVICE + ENTITIES + SETUP + COMPOSITION


def modules(*names: str) -> re.Pattern[str]:
    """Match the files of the given package modules by their path inside the package."""
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"(^|/){PACKAGE}/({alternatives})\.py$")


def external(*names: str) -> re.Pattern[str]:
    """Match the given top-level external packages and their submodules."""
    alternatives = "|".join(re.escape(name) for name in names)
    return re.compile(rf"^({alternatives})(\.|$)")


def package_files(*names: str) -> FilesShouldCondition:
    return project_files(str(PROJECT_ROOT)).in_path(modules(*names))


def test_every_module_is_assigned_to_a_layer() -> None:
    # Negative dependency rules pass silently for unmatched files, so make sure
    # every module is covered and every layer name refers to an existing file.
    package_root = PROJECT_ROOT / PACKAGE
    on_disk = {
        path.relative_to(package_root).with_suffix("").as_posix()
        for path in package_root.rglob("*.py")
    }
    assert on_disk == set(ALL_MODULES)


def test_package_has_no_cycles() -> None:
    assert_passes(
        project_files(str(PROJECT_ROOT))
        .in_path(re.compile(rf"(^|/){PACKAGE}/"))
        .should()
        .have_no_cycles()
    )


@pytest.mark.parametrize("module", FOUNDATION)
def test_foundation_only_depends_on_constants(module: str) -> None:
    assert_passes(
        package_files(module)
        .should()
        .depend_on_files()
        .in_path(modules("const"))
        .because("constants, configuration and state models are the base layer")
    )


def test_transport_does_not_depend_on_the_package() -> None:
    assert_passes(
        package_files(*TRANSPORT)
        .should_not()
        .depend_on_files()
        .in_path(modules(*ALL_MODULES))
        .because("the TCP client must stay independent so setup can reuse it")
    )


def test_device_does_not_depend_on_upper_layers() -> None:
    assert_passes(
        package_files(*DEVICE)
        .should_not()
        .depend_on_files()
        .in_path(modules(*ENTITIES, *SETUP, *COMPOSITION))
        .because("entities subscribe to the device, never the other way round")
    )


@pytest.mark.parametrize("entity", ENTITIES)
def test_entities_are_isolated(entity: str) -> None:
    others = tuple(name for name in ENTITIES if name != entity)
    assert_passes(
        package_files(entity)
        .should_not()
        .depend_on_files()
        .in_path(modules(*others, *TRANSPORT, *SETUP, "__init__", "__main__"))
        .because("entities talk to the processor only through StormAudioDevice")
    )


def test_simple_commands_do_not_depend_on_entities() -> None:
    assert_passes(
        package_files("simple_commands")
        .should_not()
        .depend_on_files()
        .in_path(modules(*ENTITIES, *TRANSPORT, *SETUP, "__init__", "__main__"))
    )


def test_setup_and_discovery_do_not_depend_on_runtime() -> None:
    assert_passes(
        package_files(*SETUP)
        .should_not()
        .depend_on_files()
        .in_path(modules(*DEVICE, *ENTITIES, "simple_commands", "__init__", "__main__"))
        .because("setup only validates the connection and creates the config")
    )


def test_only_entry_point_depends_on_composition_root() -> None:
    assert_passes(
        package_files(*(name for name in ALL_MODULES if name != "__main__"))
        .should_not()
        .depend_on_files()
        .in_path(modules("__init__", "__main__"))
    )


def test_core_does_not_depend_on_ucapi() -> None:
    assert_passes(
        package_files(*FOUNDATION, *TRANSPORT, *DEVICE, "discover", "simple_commands")
        .should_not()
        .depend_on_external_modules()
        .matching(external("ucapi"))
        .because("Remote API types belong to the entity and setup layers")
    )


def test_foundation_and_transport_do_not_depend_on_framework() -> None:
    assert_passes(
        package_files(*FOUNDATION, *TRANSPORT, "simple_commands")
        .should_not()
        .depend_on_external_modules()
        .matching(external("ucapi", "ucapi_framework"))
        .because("protocol and state logic must stay framework-independent")
    )


def test_modules_stay_small() -> None:
    assert_passes(
        metrics(str(PROJECT_ROOT))
        .in_path(re.compile(rf"(^|/){PACKAGE}/"))
        .count()
        .lines_of_code()
        .should_be_below(1000)
    )
