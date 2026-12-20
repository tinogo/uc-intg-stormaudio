"""Architecture rules for the integration package, checked with ArchUnitPython."""

import re
import sys
from pathlib import Path

import pytest
from archunitpython import assert_passes, metrics, project_files, project_layers
from archunitpython.files.assertion.custom_file_logic import FileInfo
from archunitpython.files.fluentapi.files import FilesShouldCondition

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "uc_intg_stormaudio"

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
        "zone_media_player",
    )
)
LAYERS: dict[str, tuple[str, ...]] = {
    "const": ("const",),
    "config": ("config",),
    "device_attributes": ("device_attributes",),
    "helpers": ("helpers",),
    "stormaudio": ("stormaudio",),
    "device": ("device",),
    "simple_commands": ("simple_commands",),
    "zone": ("zone",),
    "entities": ENTITIES,
    "discovery": ("discover",),
    "setup": ("setup",),
    "composition_root": ("__init__",),
    "entry_point": ("__main__",),
}
FOUNDATION = ("const", "config", "device_attributes", "helpers")
# Allowlist of the layers each layer may import; anything not listed is a violation.
ALLOWED_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "const": (),
    "config": ("const",),
    "device_attributes": ("const",),
    "helpers": ("const",),
    "stormaudio": (),
    "device": (*FOUNDATION, "stormaudio"),
    "simple_commands": (*FOUNDATION, "device"),
    "zone": (*FOUNDATION, "device"),
    "entities": (*FOUNDATION, "device", "simple_commands", "zone"),
    "discovery": (*FOUNDATION, "stormaudio"),
    "setup": (*FOUNDATION, "stormaudio", "discovery"),
    "composition_root": tuple(
        layer for layer in LAYERS if layer not in ("composition_root", "entry_point")
    ),
    "entry_point": ("composition_root",),
}
# Third-party packages each layer may import; the standard library is always allowed.
ALLOWED_THIRD_PARTY: dict[str, tuple[str, ...]] = {
    "const": (),
    "config": (),
    "device_attributes": (),
    "helpers": (),
    "stormaudio": (),
    "device": ("ucapi_framework",),
    "simple_commands": (),
    "zone": (),
    "entities": ("ucapi", "ucapi_framework"),
    "discovery": ("ucapi_framework",),
    "setup": ("ucapi", "ucapi_framework"),
    "composition_root": ("ucapi_framework",),
    "entry_point": (),
}
STANDARD_LIBRARY = tuple(sorted(sys.stdlib_module_names))
# Standard library modules for network access; discovery resolves mDNS addresses.
NETWORK_MODULES = (
    "socket",
    "ssl",
    "http",
    "urllib",
    "asyncio.streams",
)
NETWORK_OWNERS = ("stormaudio", "discover")
ENTITY_CLASS = re.compile(r"^class \w+\([^)]*\bEntity\b", re.MULTILINE)
ALL_MODULES = tuple(module for modules_ in LAYERS.values() for module in modules_)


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


def modules_except(*names: str) -> tuple[str, ...]:
    return tuple(module for module in ALL_MODULES if module not in names)


def defines_entity(file: FileInfo) -> bool:
    return bool(ENTITY_CLASS.search(file.content))


def test_every_module_is_assigned_to_a_layer() -> None:
    # Layer rules skip files outside every layer, so make sure every module is
    # covered and every layer entry refers to an existing file.
    package_root = PROJECT_ROOT / PACKAGE
    on_disk = {
        path.relative_to(package_root).with_suffix("").as_posix()
        for path in package_root.rglob("*.py")
    }
    assert sorted(ALL_MODULES) == sorted(on_disk)


def test_every_layer_has_dependency_rules() -> None:
    assert ALLOWED_DEPENDENCIES.keys() == LAYERS.keys()
    assert ALLOWED_THIRD_PARTY.keys() == LAYERS.keys()


@pytest.mark.parametrize("layer", LAYERS)
def test_layer_pattern_matches_analysed_files(layer: str) -> None:
    # The layered rule silently ignores a layer whose pattern matches nothing,
    # whereas a file rule reports an empty selection as a violation.
    pattern = modules(*LAYERS[layer])
    assert_passes(package_files(*LAYERS[layer]).should().be_in_path(pattern))


def test_layers_only_depend_on_allowed_layers() -> None:
    architecture = project_layers(str(PROJECT_ROOT))
    for name, names in LAYERS.items():
        architecture = architecture.layer(name).defined_by(modules(*names))
    for name, allowed in ALLOWED_DEPENDENCIES.items():
        architecture = architecture.where_layer(name).may_only_depend_on_layers(
            *allowed
        )
    assert_passes(architecture)


def test_package_has_no_cycles() -> None:
    assert_passes(
        project_files(str(PROJECT_ROOT))
        .in_path(re.compile(rf"(^|/){PACKAGE}/"))
        .should()
        .have_no_cycles()
    )


@pytest.mark.parametrize("entity", ENTITIES)
def test_entities_are_isolated(entity: str) -> None:
    # The layered rule ignores dependencies within a layer, so check them here.
    others = tuple(name for name in ENTITIES if name != entity)
    assert_passes(
        package_files(entity)
        .should_not()
        .depend_on_files()
        .in_path(modules(*others))
        .because("entities talk to the processor only through StormAudioDevice")
    )


@pytest.mark.parametrize("layer", LAYERS)
def test_layers_only_use_allowed_third_party_packages(layer: str) -> None:
    assert_passes(
        package_files(*LAYERS[layer])
        .should()
        .depend_on_external_modules()
        .matching(external(*STANDARD_LIBRARY, *ALLOWED_THIRD_PARTY[layer]))
        .because(
            "Remote API and framework types stay out of the protocol and state logic"
        )
    )


def test_only_transport_and_discovery_use_network_modules() -> None:
    assert_passes(
        package_files(*modules_except(*NETWORK_OWNERS))
        .should_not()
        .depend_on_external_modules()
        .matching(external(*NETWORK_MODULES))
        .because("network access belongs in stormaudio.py and discover.py")
    )


def test_only_transport_opens_connections() -> None:
    assert_passes(
        package_files(*modules_except("stormaudio"))
        .should()
        .adhere_to(
            lambda file: bool(file.content) and "open_connection" not in file.content,
            "opens a network connection outside stormaudio.py",
        )
    )


def test_entity_classes_live_in_entities_package() -> None:
    assert_passes(
        package_files(*modules_except(*ENTITIES))
        .should()
        .adhere_to(
            lambda file: bool(file.content) and not defines_entity(file),
            "defines an entity outside the entities package",
        )
    )


def test_entity_modules_define_an_entity() -> None:
    assert_passes(
        package_files(*(name for name in ENTITIES if name != "entities/__init__"))
        .should()
        .adhere_to(defines_entity, "entity module without an entity class")
    )


def test_modules_stay_small() -> None:
    package = re.compile(rf"(^|/){PACKAGE}/")
    assert_passes(
        metrics(str(PROJECT_ROOT))
        .in_path(package)
        .count()
        .lines_of_code()
        .should_be_below(800)
    )
    assert_passes(
        metrics(str(PROJECT_ROOT))
        .in_path(package)
        .count()
        .imports()
        .should_be_below(20)
    )


def test_classes_stay_small() -> None:
    assert_passes(
        metrics(str(PROJECT_ROOT))
        .in_path(re.compile(rf"(^|/){PACKAGE}/"))
        .count()
        .method_count()
        .should_be_below(100)
    )
