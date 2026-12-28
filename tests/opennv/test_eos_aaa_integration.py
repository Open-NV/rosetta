from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.references import check_references


def device(model):
    return model[ROOT]["aaa-servers"]


def test_eos_endpoint_vrf_reference_is_reported_and_implicit_vrf_resolves_it():
    native = (
        "tacacs-server host 192.0.2.51 vrf AAA-MGMT\n"
        "aaa group server tacacs+ LAB-TAC\n"
        " server 192.0.2.51 vrf AAA-MGMT\n"
    )
    model = parse("eos", native)
    issues = check_references(model)
    assert [(issue.code, issue.item) for issue in issues] == [("aaa-eos-host-vrf", 1)]
    assert check_references(model, implicit_vrfs=("AAA-MGMT",)) == ()
    assert parse("eos", translate("eos", model)) == model


def test_qualified_and_simple_members_match_address_port_and_vrf_identity():
    native = (
        "tacacs-server host 192.0.2.52 vrf BLUE\n"
        "tacacs-server host 192.0.2.52 vrf BLUE port 5049 timeout 12\n"
        "aaa group server tacacs+ LAB-TAC\n"
        " server 192.0.2.52 vrf BLUE port 5049\n"
        " server 192.0.2.52 vrf BLUE\n"
    )
    model = parse("eos", native)
    endpoint = device(model)["eos-endpoints"]
    assert [host.get("port", 49) for host in endpoint["eos-host"]] == [49, 5049]
    assert [member.get("port", 49) for member in endpoint["eos-group"][0]["eos-member"]] == [
        5049,
        49,
    ]
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        # A RADIUS group cannot resolve a TACACS+ endpoint at the same address.
        "tacacs-server host 192.0.2.53\naaa group server radius LAB\n server 192.0.2.53\n",
        # A port-qualified host is not the default-port endpoint.
        "tacacs-server host 192.0.2.54 port 5049\naaa group server tacacs+ LAB\n server 192.0.2.54\n",
        # Same effective endpoint with omitted versus explicit default port is a duplicate.
        "tacacs-server host 192.0.2.55\ntacacs-server host 192.0.2.55 port 49\n",
    ],
)
def test_wrong_protocol_missing_nondefault_port_and_repeated_default_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


def test_multiple_ordered_groups_can_share_address_and_keep_distinct_ports():
    native = (
        "tacacs-server host 192.0.2.56\n"
        "tacacs-server host 192.0.2.56 port 5049\n"
        "aaa group server tacacs+ LAB-PRIMARY\n"
        " server 192.0.2.56 port 5049\n"
        " server 192.0.2.56\n"
        "aaa group server tacacs+ LAB-SECONDARY\n"
        " server 192.0.2.56\n"
    )
    model = parse("eos", native)
    groups = device(model)["eos-endpoints"]["eos-group"]
    assert [group["name"] for group in groups] == ["LAB-PRIMARY", "LAB-SECONDARY"]
    assert [member.get("port", 49) for member in groups[0]["eos-member"]] == [5049, 49]
    assert len(groups[1]["eos-member"]) == 1
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "mutate",
    [
        lambda endpoints: endpoints["eos-host"][0].update(position=True),
        lambda endpoints: endpoints["eos-host"][0].update(protocol="radius"),
        lambda endpoints: endpoints["eos-host"][0].update(port=65536),
        lambda endpoints: endpoints["eos-host"][0].update(secret="forbidden"),
        lambda endpoints: endpoints["eos-group"][0]["eos-member"][0].update(port=5000),
    ],
)
def test_public_translation_rejects_malformed_or_unresolved_endpoint_data(mutate):
    model = parse(
        "eos",
        "tacacs-server host 192.0.2.57 port 5049\n"
        "aaa group server tacacs+ LAB\n"
        " server 192.0.2.57 port 5049\n",
    )
    broken = deepcopy(model)
    mutate(device(broken)["eos-endpoints"])
    with pytest.raises(ConfigError):
        translate("eos", broken)


def test_secrets_are_rejected_and_valid_eos_model_cannot_cross_profiles():
    with pytest.raises(ConfigError):
        parse("eos", "tacacs-server host 192.0.2.58 key do-not-store\n")
    model = parse("eos", "tacacs-server host 192.0.2.58 single-connection\n")
    with pytest.raises(ConfigError):
        translate("nxos", model)
