"""Authorization metadata is deliberately isolated from credential material."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2] / "fixtures/research"
CASES = [
    (profile, case)
    for profile in PLATFORMS
    for case in json.loads((BASE / f"{profile}.json").read_text())
    if case["feature"] == "local-users-and-rbac" and profile != "sonic"
]


@pytest.mark.parametrize("profile,case", CASES, ids=[c["id"] for _, c in CASES])
def test_local_access_is_profile_specific(profile, case):
    data = parse(profile, case["native"])
    assert data[ROOT]["local-access"]["profile"] == profile
    assert check_references(data) == ()
    native = translate(profile, data)
    assert merge(data, data) == parse(profile, native) == data
    if profile == "vyos":
        require_valid(native)
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, data)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "eos"])
@pytest.mark.parametrize("level", [0, 1, 5, 14, 15])
def test_authorization_metadata_bounds(profile, level):
    role = " role network-operator" if profile == "eos" else ""
    native = f"username lab-operator privilege {level}{role}\n"
    assert translate(profile, parse(profile, native)) == native


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "username LAB privilege 16"),
        ("ios", "username LAB privilege 1\nusername LAB privilege 5"),
        ("iosxe", "username LAB privilege 5 role network-admin"),
        ("iosxe_sdwan", "system\n username LAB privilege 5"),
        ("eos", "username LAB privilege 1"),
        ("eos", "username LAB privilege 1 role network-operator nopassword"),
        ("nxos", "role name standby"),
        ("nxos", "role name abcdefghijklmnopq\n rule 4 permit read feature router-bgp"),
        (
            "nxos",
            "role name LAB\n rule 1 permit read feature router-bgp\n rule 1 deny read feature router-bgp",
        ),
        ("nxos", "role name LAB\n rule 257 deny read feature router-bgp"),
        ("nxos", "role name LAB\n rule 5 permit command show .*"),
        ("iosxr", "taskgroup LAB\n task read unknown-task"),
        ("iosxr", "taskgroup LAB\n task read bgp\n task read bgp"),
        ("iosxr", "taskgroup LAB\n inherit taskgroup other"),
        ("vyos", "set system login operator-group LAB command-policy allow '*'"),
        (
            "vyos",
            "set system login operator-group LAB command-policy allow 'show interfaces | more'",
        ),
        (
            "vyos",
            "set system login operator-group LAB command-policy allow 'show interfaces'\nset system login operator-group LAB command-policy allow 'show interfaces'",
        ),
    ],
)
def test_ambiguous_or_unsupported_privileges_are_refused(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "profile,prefix",
    [
        ("ios", "username LAB privilege 5 secret "),
        ("iosxe", "username LAB privilege 5 password "),
        ("iosxe_sdwan", "username LAB privilege 5 secret 9 "),
        ("eos", "username LAB privilege 5 role network-operator secret "),
        ("vyos", "set system login user lab authentication encrypted-password "),
    ],
)
def test_credentials_are_rejected_without_values_in_diagnostics(profile, prefix):
    marker = "EXAMPLE_DO_NOT_STORE"
    with pytest.raises(ConfigError) as error:
        parse(profile, prefix + marker)
    assert marker not in str(error.value)


def test_group_checker_and_replacement_safeguard():
    data = parse("vyos", "set system login user example operator group OBSERVE")
    issues = check_references(data)
    assert len(issues) == 1 and issues[0].code == "operator-group"
    assert "OBSERVE" not in str(issues)
    other = parse("vyos", "set system login user example operator group ROUTING")
    with pytest.raises(ConfigError):
        merge(data, other)
    data[ROOT]["local-access"]["operator-membership"][0]["group"] = []
    with pytest.raises(ConfigError):
        validate(data)


def test_unsupported_account_leaves_cannot_be_smuggled_into_a_model():
    data = parse("iosxe", "username LAB privilege 1")
    data[ROOT]["local-access"]["account-privilege"][0]["password"] = "OMITTED"
    with pytest.raises(ConfigError):
        translate("iosxe", data)
