import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.cisco_boot import Projection, render, validate

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / "fixtures/research"


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


def test_research_cases_match_expected_native_order():
    ios = json.loads((RESEARCH / "ios.json").read_text())
    xe = json.loads((RESEARCH / "iosxe.json").read_text())
    nx = json.loads((RESEARCH / "nxos.json").read_text())
    cases = {
        "ios": next(row for row in ios if row["id"] == "ios-boot-variable-flash"),
        "iosxe": next(row for row in xe if row["id"] == "iosxe-asr900-install-boot-path"),
        "nxos": next(row for row in nx if row["id"] == "nxos-boot-secondary-supervisor-variable"),
    }
    for profile, case in cases.items():
        projection = Projection(profile)
        for line in case["native"].splitlines():
            assert projection.consume(stmt(line))
        assert render(profile, projection.data()) == case["native"]


@pytest.mark.parametrize(
    "profile,commands",
    [
        ("ios", ["boot system flash0: primary.bin", "boot system flash0: fallback.bin"]),
        (
            "iosxe",
            [
                "boot system bootflash:Image/packages.conf",
                "boot system bootflash:backup/packages.conf",
            ],
        ),
    ],
)
def test_ios_family_fallback_order_is_preserved(profile, commands):
    projection = Projection(profile)
    for command in commands:
        assert projection.consume(stmt(command))
    data = projection.data()
    assert [row["path"] for row in data["boot-entry"]] == [
        command.removeprefix("boot system ").replace(": ", ":") for command in commands
    ]
    assert [row["order"] for row in data["boot-entry"]] == [1, 2]
    expected = commands
    assert render(profile, data) == "\n".join(expected) + "\n"


def test_nxos_supervisors_are_explicit_and_independent():
    projection = Projection("nxos")
    assert projection.consume(stmt("boot nxos bootflash:nxos-one.bin sup-1"))
    assert projection.consume(stmt("boot nxos bootflash:nxos-two.bin sup-2"))
    data = projection.data()
    assert [(row["supervisor"], row["path"]) for row in data["boot-entry"]] == [
        ("sup-1", "bootflash:nxos-one.bin"),
        ("sup-2", "bootflash:nxos-two.bin"),
    ]
    assert render("nxos", data) == (
        "boot nxos bootflash:nxos-one.bin sup-1\nboot nxos bootflash:nxos-two.bin sup-2\n"
    )


@pytest.mark.parametrize(
    "profile,command",
    [
        ("ios", "boot system tftp://192.0.2.1/image.bin"),
        ("iosxe", "boot system bootflash:../image.bin"),
        ("nxos", "boot nxos bootflash:nxos.bin sup-2 sup-1"),
        ("nxos", "boot nxos bootflash:nxos.bin sup-3"),
        ("ios", "boot system rom"),
        ("iosxe", "boot system switch all flash:packages.conf"),
    ],
)
def test_remote_ambiguous_and_unsupported_boot_forms_rejected(profile, command):
    projection = Projection(profile)
    with pytest.raises(ConfigError):
        projection.consume(stmt(command))


@pytest.mark.parametrize(
    "profile,command",
    [
        ("ios", "boot system flash0:"),
        ("ios", "boot system bootflash:wrong.bin"),
        ("ios", "boot system flash0: ../image.bin"),
        ("ios", "boot system flash0: folder/./image.bin"),
        ("ios", "boot system flash0: folder//image.bin"),
        ("ios", "boot system flash0: image.cfg"),
        ("iosxe", "boot system flash0: image.bin"),
        ("iosxe", "boot system bootflash:../image.bin"),
        ("iosxe", "boot system bootflash:Image/./packages.conf"),
        ("iosxe", "boot system bootflash:Image/image.cfg"),
        ("nxos", "boot nxos flash0:image.bin sup-1"),
        ("nxos", "boot nxos bootflash:../image.bin sup-1"),
        ("nxos", "boot nxos bootflash:image.cfg sup-1"),
    ],
)
def test_malformed_local_paths_and_cross_profile_filesystems_rejected(profile, command):
    projection = Projection(profile)
    with pytest.raises(ConfigError):
        projection.consume(stmt(command))


def test_duplicate_conflicting_and_bad_order_entries_rejected():
    projection = Projection("ios")
    assert projection.consume(stmt("boot system flash0:one.bin"))
    with pytest.raises(ConfigError):
        projection.consume(stmt("boot system flash0:one.bin"))
    nxos = Projection("nxos")
    assert nxos.consume(stmt("boot nxos bootflash:one.bin sup-2"))
    with pytest.raises(ConfigError):
        nxos.consume(stmt("boot nxos bootflash:two.bin sup-2"))
    data = {
        "profile": "ios",
        "boot-entry": [
            {"order": 1, "path": "flash0:one.bin"},
            {"order": 3, "path": "flash0:two.bin"},
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("profile", ["eos", "iosxr", "iosxe_sdwan", "sonic", "vyos"])
def test_profiles_are_restricted_and_renderer_cannot_change_them(profile):
    with pytest.raises(ConfigError):
        Projection(profile)
    data = {
        "profile": "iosxe",
        "boot-entry": [{"order": 1, "path": "bootflash:Image/packages.conf"}],
    }
    with pytest.raises(ConfigError):
        render(profile, data)


@pytest.mark.parametrize(
    ("suffix", "scope"),
    [("", "unspecified"), (" sup-1 sup-2", "both"), (" sup-1", "sup-1"), (" sup-2", "sup-2")],
)
def test_explicit_dual_and_unspecified_scope_are_distinct(suffix, scope):
    from opennv_rosetta import ROOT, check_device, parse, translate

    text = f"boot nxos bootflash:lab.bin{suffix}\n"
    model = parse("nxos", text)
    assert model[ROOT]["cisco-boot"]["boot-entry"][0]["supervisor"] == scope
    assert translate("nxos", model) == text
    assert (
        "cisco-boot-filesystem-and-recovery-review-required"
        in check_device("nxos", text).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    for extra in ("", " sup-1 sup-2", suffix):
        with pytest.raises(ConfigError):
            parse("nxos", text + f"boot nxos bootflash:second.bin{extra}\n")


def test_boot_order_is_semantic_and_local_path_cannot_inject_commands():
    from opennv_rosetta import check_device

    a, b = "boot system flash0: A.bin\n", "boot system flash0: B.bin\n"
    assert check_device("ios", a + b, readback=b + a).comparison == "different"
    for path in [
        "flash0:\nreload.bin",
        "flash0: .bin",
        "flash0: .hidden/../image.bin",
        "flash0: one.bin",
    ]:
        with pytest.raises(ConfigError):
            render("ios", {"profile": "ios", "boot-entry": [{"order": 1, "path": path}]})
