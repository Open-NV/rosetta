import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.nxos_fex import Projection, render, validate

ROOT = Path(__file__).resolve().parents[2]


def project(text):
    projection = Projection("nxos")
    for statement in inspect("nxos", text).statements:
        projection.consume(statement)
    return projection.data()


def test_existing_nexus_hardware_fixture_projects_and_round_trips():
    cases = json.loads((ROOT / "fixtures/hardware/nxos.json").read_text())
    row = next(item for item in cases if item["id"] == "nxos-n9k-hardware-fex-uplink")
    data = project(row["native"])
    assert data == {
        "profile": "nxos",
        "feature-set": True,
        "fex": [{"id": 101, "max-links": 1}],
        "uplink": [{"name": "port-channel101", "kind": "port-channel", "fex-id": 101}],
    }
    assert project(render("nxos", data)) == data


def test_all_new_fex_hardware_variants_use_their_scoped_activation_form():
    cases = json.loads((ROOT / "fixtures/hardware/nxos.json").read_text())
    rows = [
        item
        for item in cases
        if item["id"]
        in {
            "nxos-fex-static-pinning-4",
            "nxos-fex-static-pinning-8",
            "nxos-n6k-fex-ethernet-fabric-uplink",
            "nxos-n9k-fex-multiple-port-channel-associations",
            "nxos-n9k-fex-port-channel-fex-id-199",
        }
    ]
    assert len(rows) == 5
    for row in rows:
        data = project(row["native"])
        assert data["feature-set"] is ("Nexus 6000" not in row["scope"])
        assert project(render("nxos", data)) == data


def test_ethernet_and_multiple_port_channel_associations_round_trip():
    source = (
        "install feature-set fex\nfeature-set fex\nfex 103\nfex 104\n"
        "interface Ethernet1/28\n fex associate 103\n switchport mode fex-fabric\n"
        "interface port-channel10\n switchport mode fex-fabric\n fex associate 104\n"
    )
    data = project(source)
    assert [row["kind"] for row in data["uplink"]] == ["ethernet", "port-channel"]
    assert project(render("nxos", data)) == data


def test_nexus6000_legacy_feature_activation_round_trips_as_false():
    source = (
        "feature fex\nfex 102\n pinning max-links 4\n"
        "interface Ethernet1/1\n switchport mode fex-fabric\n fex associate 102\n"
        "interface Ethernet1/2\n switchport mode fex-fabric\n fex associate 102\n"
    )
    data = project(source)
    assert data["feature-set"] is False
    rendered = render("nxos", data)
    assert rendered.startswith("feature fex\nfex 102\n")
    assert "install feature-set fex" not in rendered
    assert project(rendered) == data


@pytest.mark.parametrize(
    "source",
    [
        "feature fex\ninstall feature-set fex\nfeature-set fex\nfex 101\n",
        "feature-set fex\nfeature fex\nfex 101\n",
        "install feature-set fex\nfeature fex\nfex 101\n",
        "feature-set fex\nfex 101\n",
        "install feature-set fex\nfex 101\n",
    ],
)
def test_hybrid_or_incomplete_feature_activation_fails_closed(source):
    with pytest.raises(ConfigError):
        project(source)


@pytest.mark.parametrize("max_links", [1, 4, 8])
def test_static_pinning_max_links_documented_range(max_links):
    data = project(
        f"install feature-set fex\nfeature-set fex\nfex 101\n pinning max-links {max_links}\n"
        "interface port-channel1\n switchport mode fex-fabric\n fex associate 101\n"
    )
    assert data["fex"] == [{"id": 101, "max-links": max_links}]


@pytest.mark.parametrize(
    "source",
    [
        "install feature-set fex\nfeature-set fex\nfex 100\n",
        "install feature-set fex\nfeature-set fex\nfex 101\n pinning max-links 9\n",
        "install feature-set fex\nfeature-set fex\nfex 101\nfex 101\n",
        "install feature-set fex\nfeature-set fex\nfex 101\n pinning max-links 2\n pinning max-links 3\n",
        "install feature-set fex\nfeature-set fex\nfex 101\ninterface port-channel1\n fex associate 101\n",
        "install feature-set fex\nfeature-set fex\nfex 101\ninterface port-channel1\n switchport mode fex-fabric\n fex associate 102\n",
        "install feature-set fex\nfeature-set fex\nfex 101\ninterface Ethernet1/1\n fex associate 101\n",
        "install feature-set fex\nfeature-set fex\nfex 101\ninterface port-channel1\n switchport mode fex-fabric\n fex associate 101\n fex associate 101\n",
        "install feature-set fex\nfeature-set fex\nfex 101\n description bad\n",
        "install feature-set fex\nfeature-set fex\nfex 101\ninterface port-channel1\n fex associate 101\n  fex associate 101\n",
    ],
)
def test_invalid_duplicate_wrong_scope_or_unpaired_settings_fail_closed(source):
    with pytest.raises(ConfigError):
        project(source)


def test_generic_switchport_is_not_owned_by_fex_projection():
    data = project(
        "install feature-set fex\nfeature-set fex\nfex 101\n"
        "interface port-channel1\n switchport\n switchport mode fex-fabric\n fex associate 101\n"
    )
    assert data["uplink"] == [{"name": "port-channel1", "kind": "port-channel", "fex-id": 101}]


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe", "feature-set": True, "fex": [{"id": 101}], "uplink": []},
        {"profile": "nxos", "feature-set": True, "fex": [{"id": True}], "uplink": []},
        {
            "profile": "nxos",
            "feature-set": True,
            "fex": [{"id": 101, "max-links": True}],
            "uplink": [],
        },
        {"profile": "nxos", "feature-set": 0, "fex": [{"id": 101}], "uplink": []},
        {
            "profile": "nxos",
            "feature-set": True,
            "fex": [{"id": 101}],
            "uplink": [
                {"name": "port-channel1", "kind": "port-channel", "fex-id": 101},
                {"name": "port-channel1", "kind": "port-channel", "fex-id": 101},
            ],
        },
    ],
)
def test_typed_validation_rejects_invalid_profile_values_and_duplicates(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_rejects_profile_mismatch():
    data = {"profile": "nxos", "feature-set": True, "fex": [{"id": 101}], "uplink": []}
    with pytest.raises(ConfigError, match="cannot change profiles"):
        render("eos", data)
