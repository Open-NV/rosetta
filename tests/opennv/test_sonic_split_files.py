from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_split import parse, render

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "sonic-split"
DAEMONS = (
    "bgpd.conf",
    "isisd.conf",
    "ripd.conf",
    "ripngd.conf",
    "eigrpd.conf",
    "ospfd.conf",
    "ospf6d.conf",
)
ROUTING_ROOT = "opennv-sonic-frr-routing:routing-config"


def example_files(*names: str) -> dict[str, str]:
    selected = names or ("config_db.json", *DAEMONS)
    return {name: (EXAMPLE / name).read_text() for name in selected}


def test_complete_example_bundle_round_trips():
    files = example_files()
    models = parse(files)

    assert set(models) == set(files)
    assert render(parse(render(models))) == render(models)
    assert parse(render(models)) == models


@pytest.mark.parametrize("daemon", DAEMONS)
def test_each_supported_daemon_can_be_used_as_a_subset(daemon):
    files = example_files("config_db.json", daemon)

    assert parse(render(parse(files))) == parse(files)


def test_model_side_validation_rejects_unknown_fields():
    models = parse(example_files("config_db.json", "ospfd.conf"))
    changed = deepcopy(models)
    changed["ospfd.conf"][ROUTING_ROOT]["ospf-router"]["maximum-paths-typo"] = 2

    with pytest.raises(ConfigError):
        render(changed)


def test_editing_one_ospf_cost_preserves_other_models_and_settings():
    files = example_files()
    models = parse(files)
    changed = deepcopy(models)
    interfaces = changed["ospfd.conf"][ROUTING_ROOT]["ospf-interface"]
    ethernet0 = next(row for row in interfaces if row["name"] == "Ethernet0")
    ethernet0["cost"] = 77

    rendered = render(changed)
    assert rendered["ospfd.conf"] != files["ospfd.conf"]
    assert "ip ospf cost 77" in rendered["ospfd.conf"]
    assert "ip ospf cost 20" in rendered["ospfd.conf"]
    assert {name: value for name, value in rendered.items() if name != "ospfd.conf"} == {
        name: value for name, value in render(models).items() if name != "ospfd.conf"
    }
    reread = parse(rendered)
    reread_interfaces = reread["ospfd.conf"][ROUTING_ROOT]["ospf-interface"]
    assert next(row for row in reread_interfaces if row["name"] == "Ethernet0")["cost"] == 77


@pytest.mark.parametrize(
    "files",
    [
        {"ospfd.conf": "router ospf\n ospf router-id 192.0.2.2\n!\n"},
        {
            "config_db.json": '{"DEVICE_METADATA":{"localhost":{"docker_routing_config_mode":"unified"}}}',
            "ospfd.conf": "router ospf\n ospf router-id 192.0.2.2\n!\n",
        },
        {**example_files(), "unexpected.conf": "!\n"},
        {
            "config_db.json": example_files("config_db.json")["config_db.json"],
            "ripd.conf": "router rip\n version 2\n!\nrouter ripng\n!\n",
        },
        {
            "config_db.json": example_files("config_db.json")["config_db.json"],
            "isisd.conf": "router ospf\n ospf router-id 192.0.2.2\n!\nrouter isis LAB\n net 49.0001.0000.0000.0002.00\n!\n",
        },
        {
            "config_db.json": example_files("config_db.json")["config_db.json"],
            "ripngd.conf": "router rip\n version 2\n!\n",
        },
        {
            "config_db.json": example_files("config_db.json")["config_db.json"],
            "ospfd.conf": "interface Ethernet9\n ip ospf area 0.0.0.0\n!\nrouter ospf\n ospf router-id 192.0.2.2\n!\n",
        },
        {
            "config_db.json": example_files("config_db.json")["config_db.json"].replace(
                '"Ethernet0": {"admin_status": "up"}', '"Ethernet0": {"admin_status": "down"}'
            ),
            "ospfd.conf": example_files("ospfd.conf")["ospfd.conf"],
        },
        {
            "config_db.json": example_files("config_db.json")["config_db.json"].replace(
                '"frr_mgmt_framework_config": "false"', '"frr_mgmt_framework_config": "true"'
            ),
            "bgpd.conf": example_files("bgpd.conf")["bgpd.conf"],
        },
    ],
)
def test_invalid_file_sets_are_rejected(files):
    with pytest.raises(ConfigError):
        parse(files)


def test_mixed_ospf_and_isis_in_one_file_is_rejected():
    files = example_files("config_db.json", "ospfd.conf")
    files["ospfd.conf"] += "router isis LAB\n net 49.0001.0000.0000.0002.00\n!\n"

    with pytest.raises(ConfigError):
        parse(files)


def test_referenced_but_missing_config_db_interface_is_rejected():
    files = example_files("config_db.json", "ospfd.conf")
    files["config_db.json"] = files["config_db.json"].replace('    "Ethernet4": {},\n', "")

    with pytest.raises(ConfigError):
        parse(files)


def test_bgp_owned_by_config_db_cannot_also_be_in_split_file():
    files = example_files("config_db.json", "bgpd.conf")
    files["config_db.json"] = files["config_db.json"].replace(
        '  "INTERFACE": {',
        '  "BGP_GLOBALS": {"local_asn": "64512"},\n  "INTERFACE": {',
    )

    with pytest.raises(ConfigError):
        parse(files)


def test_tagged_partner_is_tied_to_the_correct_parent_and_vlan():
    import json

    samples = EXAMPLE.parents[1] / "docs/examples/extranet-sonic"
    db = json.loads((samples / "config_db-tagged.json").read_text())
    db["DEVICE_METADATA"] = json.loads(example_files("config_db.json")["config_db.json"])[
        "DEVICE_METADATA"
    ]
    files = {
        "config_db.json": json.dumps(db),
        "ripd.conf": (samples / "frr-tagged.conf").read_text(),
    }
    assert parse(render(parse(files))) == parse(files)
    bad = files["ripd.conf"].replace("Ethernet0.217", "Ethernet0.218")
    with pytest.raises(ConfigError):
        parse({**files, "ripd.conf": bad})
    db["PORT"]["Ethernet0"]["admin_status"] = "down"
    with pytest.raises(ConfigError):
        parse({**files, "config_db.json": json.dumps(db)})


def test_split_files_do_not_share_router_settings():
    raw = example_files("config_db.json", "ripd.conf", "ripngd.conf")
    models = parse(raw)
    models["ripd.conf"], models["ripngd.conf"] = models["ripngd.conf"], models["ripd.conf"]
    with pytest.raises(ConfigError):
        render(models)


def test_cannot_replace_a_protocol_without_validating_its_siblings():
    raw = example_files()
    models = parse(raw)
    del models["config_db.json"]
    with pytest.raises(ConfigError):
        render(models)
    with pytest.raises(ConfigError):
        parse({"config_db.json": raw["config_db.json"]})
    with pytest.raises(ConfigError):
        parse({**raw, "ripd.conf": raw["ripd.conf"] + "\nfpm address 127.0.0.1\n"})
