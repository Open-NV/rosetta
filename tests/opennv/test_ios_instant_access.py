import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.ios_instant_access import Projection, interface_commands, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(source):
    projection = Projection("ios")
    for statement in inspect("ios", source).statements:
        projection.consume(statement)
    return projection.data()


def test_parent_and_static_members_round_trip():
    source = (
        "interface Port-channel118\n switchport\n switchport mode fex-fabric\n fex associate 118\n"
        "interface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
        "interface TenGigabitEthernet1/2/6\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
    )
    data = project(source)
    assert data == {
        "profile": "ios",
        "client": [
            {
                "port-channel": 118,
                "fex-id": 118,
                "member": ["TenGigabitEthernet1/2/5", "TenGigabitEthernet1/2/6"],
            }
        ],
    }
    assert project(render("ios", data)) == data


def test_selected_vss_interface_names_are_case_normalized_and_accept_spaced_port_channel():
    source = (
        "interface pOrT-cHaNnEl 118\n switchport\n switchport mode fex-fabric\n fex associate 118\n"
        "interface tEnGiGaBiTeThErNeT1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
    )
    data = project(source)
    assert data["client"] == [
        {
            "port-channel": 118,
            "fex-id": 118,
            "member": ["TenGigabitEthernet1/2/5"],
        }
    ]
    assert project(render("ios", data)) == data
    candidate = parse("ios", source)
    assert candidate[ROOT]["ios-instant-access"] == data
    assert parse("ios", translate("ios", candidate)) == candidate


def test_port_channel_aliases_cannot_bypass_duplicate_ownership():
    source = (
        "interface Port-channel118\n switchport\n switchport mode fex-fabric\n fex associate 118\n"
        "interface port-channel 118\n switchport\n switchport mode fex-fabric\n fex associate 119\n"
    )
    with pytest.raises(ConfigError):
        project(source)


def test_multiple_clients_and_limit_of_42():
    source = "".join(
        f"interface Port-channel{po}\n switchport\n switchport mode fex-fabric\n fex associate {fid}\n"
        for po, fid in zip(range(1, 43), range(101, 143))
    )
    assert len(project(source)["client"]) == 42
    source += (
        "interface Port-channel43\n switchport\n switchport mode fex-fabric\n fex associate 143\n"
    )
    with pytest.raises(ConfigError, match="42"):
        project(source)


@pytest.mark.parametrize(
    "source",
    [
        "interface Port-channel0\n switchport\n",
        "interface Port-channel513\n switchport\n",
        "interface Port-channel1\n switchport mode fex-fabric\n fex associate 101\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 100\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\n fex associate 101\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\ninterface Port-channel2\n switchport\n switchport mode fex-fabric\n fex associate 101\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\ninterface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 2 mode on\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\ninterface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 1 mode active\n",
        "interface Port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\ninterface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 1 mode on\ninterface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 1 mode on\n",
    ],
)
def test_strict_invalid_or_duplicate_syntax_fails(source):
    with pytest.raises(ConfigError):
        project(source)


def test_ios_only_and_typed_validation():
    with pytest.raises(ConfigError):
        Projection("iosxe")
    with pytest.raises(ConfigError):
        validate({"profile": "nxos", "client": [{"port-channel": 1, "fex-id": 101, "member": []}]})


def test_review_required_and_member_rendering():
    data = project(
        "interface Port-channel118\n switchport\n switchport mode fex-fabric\n fex associate 118\n"
        "interface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
    )
    assert interface_commands("ios", data)["Port-channel118"][-1] == "fex associate 118"
    assert "channel-group 118 mode on" in render("ios", data)


def test_profile_model_translation_and_device_check_keep_review_flag():
    source = (
        "interface Port-channel118\n switchport\n switchport mode fex-fabric\n fex associate 118\n"
        "interface TenGigabitEthernet1/2/5\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
    )
    candidate = parse("ios", source)
    assert candidate[ROOT]["ios-instant-access"]["client"][0]["fex-id"] == 118
    rendered = translate("ios", candidate)
    assert "fex associate 118" in rendered
    assert "channel-group 118 mode on" in rendered
    assert "ios-instant-access-vss-parent-hardware-and-client-port-review-required" in {
        issue for issue in check_device("ios", source).candidate.issues
    }


_PARENT = (
    "interface Port-channel118\n switchport\n switchport mode fex-fabric\n fex associate 112\n"
)


@pytest.mark.parametrize(
    "other",
    [
        "interface Port-channel10\n description uplink\n",
        "interface TenGigabitEthernet1/0/1\n description ordinary\n",
        "interface TenGigabitEthernet1/2/7\n channel-group 20 mode active\n",
        "interface TenGigabitEthernet2/2/7\n switchport\n switchport mode access\n",
    ],
)
def test_unrelated_interfaces_remain_independent(other):
    before = parse("ios", other)
    assert "ios-instant-access" not in before[ROOT]
    both = parse("ios", other + _PARENT)
    assert parse("ios", translate("ios", both)) == both
    assert all(
        r in both[ROOT]["interfaces"]["interface"] for r in before[ROOT]["interfaces"]["interface"]
    )


@pytest.mark.parametrize(
    "extra",
    [
        " switchport mode access\n",
        " no switchport\n",
        " ip address 192.0.2.1 255.255.255.0\n",
        "interface TenGigabitEthernet1/2/7\n channel-group 118 mode active\n",
        "interface TenGigabitEthernet3/2/7\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n",
        "interface TenGigabitEthernet1/2/7\n switchport\n switchport mode fex-fabric\n channel-group 118 mode active\n",
    ],
)
def test_ia_rejects_conflicting_port_ownership_and_bad_switch(extra):
    with pytest.raises(ConfigError):
        parse("ios", _PARENT + extra)


@pytest.mark.parametrize("header", ["port-channel 118", "port-channel118", "PORT-CHANNEL118"])
def test_selected_header_and_children_normalize_as_one_block(header):
    raw = _PARENT.replace("Port-channel118", header) + " description client-access\n shutdown\n"
    raw += "interface tengigabitethernet1/2/5\n description fabric-link\n switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
    candidate = parse("ios", raw)
    rendered = translate("ios", candidate)
    assert rendered.count("interface Port-channel118\n") == 1
    assert "description client-access" in rendered and "shutdown" in rendered
    assert "interface TenGigabitEthernet1/2/5" in rendered and "description fabric-link" in rendered
    assert parse("ios", rendered) == candidate


@pytest.mark.parametrize("pieces", [("ordinary", "ia"), ("ia", "ordinary")])
def test_alias_with_non_fabric_membership_fails_in_both_orders(pieces):
    parts = {"ordinary": "interface port-channel118\n switchport mode access\n", "ia": _PARENT}
    with pytest.raises(ConfigError):
        parse("ios", "".join(parts[key] for key in pieces))


_PAIR = (
    "interface range tengigabitethernet 1/2/5, 2/2/5\n"
    " switchport\n switchport mode fex-fabric\n channel-group 118 mode on\n"
)


@pytest.mark.parametrize(
    "port", ["tengigabitethernet 1/2/5, 2/2/5", "TenGigabitEthernet1/2/5 , 2/2/5"]
)
def test_shared_fabric_group_expands_to_two_physical_links(port):
    raw = _PARENT + _PAIR.replace("tengigabitethernet 1/2/5, 2/2/5", port)
    parsed = parse("ios", raw)
    rendered = translate("ios", parsed)
    assert "interface range" not in rendered
    assert rendered.count("channel-group 118 mode on") == 2
    assert parse("ios", rendered) == parsed
    with pytest.raises(ConfigError):
        parse("iosxe", raw)


@pytest.mark.parametrize(
    "bad",
    [
        _PAIR.replace("2/2/5", "1/2/5"),
        _PAIR.replace("switchport mode fex-fabric", "switchport mode access"),
        _PAIR.replace(" mode on", " mode active"),
        _PAIR.replace("channel-group 118", "channel-group 512"),
        _PAIR + " ip address 192.0.2.1 255.255.255.0\n",
        _PAIR + "interface Te1/2/5\n description already-defined\n",
    ],
)
def test_unrelated_or_overlapping_range_children_stay_rejected(bad):
    with pytest.raises(ConfigError):
        parse("ios", _PARENT + bad)


def test_typed_alias_does_not_detach_commands_from_their_parent():
    model = parse("ios", _PARENT)
    intf = model[ROOT]["interfaces"]["interface"][0]
    intf["name"] = intf["config"]["name"] = "port-channel118"
    with pytest.raises(ConfigError):
        translate("ios", model)
