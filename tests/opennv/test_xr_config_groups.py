from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.xr_config_groups import Projection, render, validate


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


def project(rows):
    projection = Projection("iosxr")
    for command, parents in rows:
        projection.consume(stmt(command, parents))
    return projection


NATIVE = [
    ("group MTU-EDGE", ()),
    ("interface Bundle-Ether325", ("group MTU-EDGE",)),
    ("mtu 9100", ("group MTU-EDGE", "interface Bundle-Ether325")),
    ("description synthetic backbone bundle", ("group MTU-EDGE", "interface Bundle-Ether325")),
    ("end-group", ()),
    ("apply-group MTU-EDGE", ()),
]


EXPECTED = {
    "profile": "iosxr",
    "xr-group-definition": [
        {
            "name": "MTU-EDGE",
            "xr-group-interface": [
                {"name": "Bundle-Ether325", "mtu": 9100, "description": "synthetic backbone bundle"}
            ],
        }
    ],
    "apply-groups": ["MTU-EDGE"],
}


def test_literal_bundle_group_projects_and_round_trips_without_expansion():
    data = project(NATIVE).data()
    assert data == EXPECTED
    assert render("iosxr", data) == (
        "group MTU-EDGE\n"
        " interface Bundle-Ether325\n"
        "  mtu 9100\n"
        "  description synthetic backbone bundle\n"
        " !\n"
        "end-group\n"
        "apply-group MTU-EDGE\n"
    )


def test_multiple_literal_targets_groups_and_application_order_are_preserved():
    rows = [
        ("group CORE", ()),
        ("interface GigabitEthernet0/0/0/3", ("group CORE",)),
        ("mtu 9000", ("group CORE", "interface GigabitEthernet0/0/0/3")),
        ("interface HundredGigE0/0/0/8", ("group CORE",)),
        ("description upper core", ("group CORE", "interface HundredGigE0/0/0/8")),
        ("end-group", ()),
        ("group LABEL", ()),
        ("interface Bundle-Ether19", ("group LABEL",)),
        ("description transport east", ("group LABEL", "interface Bundle-Ether19")),
        ("end-group", ()),
        ("apply-group LABEL CORE", ()),
    ]
    data = project(rows).data()
    assert [group["name"] for group in data["xr-group-definition"]] == ["CORE", "LABEL"]
    assert data["apply-groups"] == ["LABEL", "CORE"]
    assert data["xr-group-definition"][0]["xr-group-interface"] == [
        {"name": "GigabitEthernet0/0/0/3", "mtu": 9000},
        {"name": "HundredGigE0/0/0/8", "description": "upper core"},
    ]
    assert data["xr-group-definition"][1]["xr-group-interface"] == [
        {"name": "Bundle-Ether19", "description": "transport east"}
    ]


@pytest.mark.parametrize(
    "rows",
    [
        [("group REGEX", ()), ("interface 'GigabitEthernet.*'", ("group REGEX",))],
        [("group 'G.*'", ())],
        [("no group X", ())],
        [("group WILD", ()), ("interface Bundle-Ether*", ("group WILD",))],
        [("group X", ()), ("interface Loopback0", ("group X",))],
        [
            ("group X", ()),
            ("interface GigabitEthernet0/0/0/0", ("group X",)),
            ("ip address 192.0.2.1/24", ("group X", "interface GigabitEthernet0/0/0/0")),
        ],
        [
            ("group X", ()),
            ("interface GigabitEthernet0/0/0/0", ("group X",)),
            ("mtu 63", ("group X", "interface GigabitEthernet0/0/0/0")),
        ],
        [
            ("group X", ()),
            ("interface GigabitEthernet0/0/0/0", ("group X",)),
            ("mtu 65536", ("group X", "interface GigabitEthernet0/0/0/0")),
        ],
        [
            ("group X", ()),
            ("interface GigabitEthernet0/0/0/0", ("group X",)),
            ("description", ("group X", "interface GigabitEthernet0/0/0/0")),
        ],
        [("apply-group X X", ())],
        [("apply-group X Y Z A B C D E F", ())],
        [("end-group", ())],
    ],
)
def test_unsupported_or_malformed_group_syntax_fails_closed(rows):
    with pytest.raises(ConfigError):
        project(rows).data()


def test_repeated_group_interface_setting_or_application_is_rejected():
    duplicate_interface = [
        ("group X", ()),
        ("interface Bundle-Ether3", ("group X",)),
        ("interface Bundle-Ether3", ("group X",)),
    ]
    with pytest.raises(ConfigError):
        project(duplicate_interface)
    duplicate_mtu = [
        ("group X", ()),
        ("interface Bundle-Ether3", ("group X",)),
        ("mtu 9000", ("group X", "interface Bundle-Ether3")),
        ("mtu 9100", ("group X", "interface Bundle-Ether3")),
    ]
    with pytest.raises(ConfigError):
        project(duplicate_mtu)
    with pytest.raises(ConfigError):
        project([("apply-group A", ()), ("apply-group B", ())])
    with pytest.raises(ConfigError):
        project([("group X", ())]).data()


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "iosxr",
            "xr-group-definition": [
                {"name": "X", "xr-group-interface": [{"name": "Bundle-Ether0", "mtu": 9000}]}
            ],
            "apply-groups": [],
        },
        {
            "profile": "iosxr",
            "xr-group-definition": [
                {"name": "X", "xr-group-interface": [{"name": "'Bundle-Ether3'", "mtu": 9000}]}
            ],
            "apply-groups": [],
        },
        {
            "profile": "iosxr",
            "xr-group-definition": [
                {"name": "X", "xr-group-interface": [{"name": "Bundle-Ether3", "mtu": True}]}
            ],
            "apply-groups": [],
        },
        {
            "profile": "iosxr",
            "xr-group-definition": [
                {
                    "name": "X",
                    "xr-group-interface": [{"name": "Bundle-Ether3", "mtu": 9000, "unknown": 1}],
                }
            ],
            "apply-groups": [],
        },
        {"profile": "iosxr", "xr-group-definition": [], "apply-groups": ["X"], "unexpected": True},
        {"profile": "iosxe", "xr-group-definition": [], "apply-groups": ["X"]},
        {"profile": "iosxr", "xr-group-definition": [], "apply-groups": []},
    ],
)
def test_direct_data_validation_is_strict(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_wrong_profile_is_rejected():
    data = project(NATIVE).data()
    with pytest.raises(ConfigError):
        render("iosxe", data)


def test_group_and_interface_are_separate_and_application_order_matters():
    from opennv_rosetta import ROOT, parse, translate
    from opennv_rosetta.device_check import check_device
    from opennv_rosetta.references import check_references

    text = (
        "interface Bundle-Ether3\n description explicit\n!\n"
        "group A\n interface Bundle-Ether3\n  description first\nend-group\n"
        "group B\n interface Bundle-Ether3\n  description second\nend-group\n"
        "apply-group B A\n"
    )
    model = parse("iosxr", text)
    assert not check_references(model)
    assert model[ROOT]["interfaces"]["interface"][0]["config"]["description"] == "explicit"
    assert model[ROOT]["xr-config-groups"]["apply-groups"] == ["B", "A"]
    assert parse("iosxr", translate("iosxr", model)) == model
    result = check_device("iosxr", text, readback=text.replace("B A", "A B"))
    assert "xr-group-inheritance-and-override-review-required" in result.candidate.issues
    assert result.comparison == "different"
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_unresolved_group_and_literal_target_are_safe_diagnostics():
    from opennv_rosetta import parse
    from opennv_rosetta.references import check_references

    text = "group A\n interface Bundle-Ether9\n  mtu 9100\nend-group\napply-group UNKNOWN"
    assert {(i.code, i.item) for i in check_references(parse("iosxr", text))} == {
        ("xr-apply-group-definition", 1),
        ("xr-group-interface", 1),
    }


@pytest.mark.parametrize(
    "suffix",
    [
        "group B\n interface Bundle-Ether2\n  mtu 9000\nend-group\nend-group",
        "end-group\nend-group",
        "apply-group A\nend-group",
        "end-group\napply-group A B C D E F G H I",
        "end-group\ninterface Bundle-Ether3\n apply-group A",
    ],
)
def test_group_termination_and_application_scope(suffix):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        parse("iosxr", "group A\n interface Bundle-Ether3\n  mtu 9000\n" + suffix)
