"""Synthetic VXLAN model controls for one disconnected SONiC VS.

The schema experiment never applies its deliberately incomplete controls.
Only the four completed candidates are used for the separate storage run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from copy import deepcopy
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIXTURES = ROOT / "fixtures/research/sonic.json"
PLAN = HERE / "campaign-vxlan-companions-4.json"
IMAGE = "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
ARCHIVE = "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
ORIGINALS = ("sonic-vxlan-tunnel", "sonic-vxlan-evpn-vlan")
MAPPING = "VXLAN_TUNNEL_MAP"
KEY = "vtep1|Vlan120"


def examples():
    plan = json.loads(PLAN.read_bytes())
    positives = [
        name + "-complete-" + encoding for name in ORIGINALS for encoding in ("prefixed", "numeric")
    ]
    if (
        plan["source_fixture_ids"] != positives
        or plan["image_config_id"] != IMAGE
        or plan["artifact_sha256"] != ARCHIVE
    ):
        raise ValueError("Unexpected VXLAN campaign inputs")
    selected = [*ORIGINALS, *positives]
    records = json.loads(FIXTURES.read_bytes())
    sources = {r["id"]: json.loads(r["native"]) for r in records if r["id"] in selected}
    result = {}
    for key in selected:
        expected = {
            "VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20"}},
            MAPPING: {KEY: {"vni": "10120"}},
        }
        if key.startswith(ORIGINALS[1]):
            expected["VXLAN_EVPN_NVO"] = {"nvo1": {"source_vtep": "vtep1"}}
        if key in positives:
            expected["VLAN"] = {"Vlan120": {"vlanid": "120"}}
            expected[MAPPING][KEY]["vlan"] = "120" if key.endswith("numeric") else "Vlan120"
        if sources[key] != expected:
            raise ValueError("Unexpected native VXLAN data")
        result[key] = sources[key]

    def variation(label):
        copy = deepcopy(result[positives[2]])
        result["sonic-vxlan-control-" + label] = copy
        return copy

    del variation("missing-map-field")[MAPPING][KEY]["vlan"]
    del variation("missing-vlan-table")["VLAN"]
    del variation("missing-tunnel")["VXLAN_TUNNEL"]
    del variation("missing-vni")[MAPPING][KEY]["vni"]
    variation("vlan-case")[MAPPING][KEY]["vlan"] = "VLAN120"
    variation("unknown-nvo-source")["VXLAN_EVPN_NVO"]["nvo1"]["source_vtep"] = "vtep9"
    variation("second-nvo")["VXLAN_EVPN_NVO"]["nvo2"] = {"source_vtep": "vtep1"}
    for n in (0, 1, 16777215, 16777216):
        variation(f"vni-{n}")[MAPPING][KEY]["vni"] = str(n)
    for value in ("121", "1", "4095", "garbage"):
        variation("vlanid-" + value)["VLAN"]["Vlan120"]["vlanid"] = value
    for value in ("1", "2", "4094", "4095"):
        candidate = variation("bridge-" + value)
        candidate["VLAN"] = {"Vlan" + value: {"vlanid": value}}
        candidate[MAPPING][KEY]["vlan"] = "Vlan" + value
    for name in ("vtep.1", "1vtep"):
        candidate = variation("tunnel-" + name.replace(".", "-"))
        candidate["VXLAN_TUNNEL"][name] = candidate["VXLAN_TUNNEL"].pop("vtep1")
        candidate[MAPPING][name + "|Vlan120"] = candidate[MAPPING].pop(KEY)
        candidate["VXLAN_EVPN_NVO"]["nvo1"]["source_vtep"] = name
    mapping = variation("dotted-map")[MAPPING]
    mapping["vtep1|map.1"] = mapping.pop(KEY)
    nvos = variation("dotted-nvo")["VXLAN_EVPN_NVO"]
    nvos["nvo.1"] = nvos.pop("nvo1")
    for label in ("tenant-blue", "map_10120_Vlan120"):
        mapping = variation(label.lower().replace("_", "-"))[MAPPING]
        mapping["vtep1|" + label] = mapping.pop(KEY)
    return result


def payload():
    return (json.dumps(examples(), indent=2) + "\n").encode("ascii")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    cli.add_argument("artifact_sha256")
    cli.add_argument("image_config_id")
    args = cli.parse_args()
    if (args.artifact_sha256, args.image_config_id) != (ARCHIVE, IMAGE):
        cli.error("The archived VS artifact and loaded image must match this plan.")
    raw = payload()
    with args.path.open("xb") as stream:
        stream.write(raw)
    print("VXLAN schema input SHA-256", hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main()
