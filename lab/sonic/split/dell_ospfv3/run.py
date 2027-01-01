"""Check translated Dell OSPFv3 intent in two isolated SONiC VS processes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, PIN, require
from lab.sonic.split.interior import guest as interior_guest
from opennv_rosetta import sonic_dell_ospfv3
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split
from opennv_rosetta.sonic_frr_link import check_link

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[3]
SOURCE = BASE.parent / "interior"
FIXTURE = ROOT / "fixtures/distribution/sonic-dell-ospfv3.json"
OWNER = "opennv.rosetta.sonic.dell-ospfv3"
IMAGE_PIN = "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
FIXTURE_SHA = "54cf682e3e585fc00bd3a3061c8356cfb6274854d1182c85a2846f51949a9c63"
LINK_GUEST_SHA = "4cf4966fa927289a6ecd1ed368e3af7d5d6361cdfff4eb304ac04eef4a4f983b"
INTERIOR_HASHES = {
    "guest.py": "00f078f820da1a0575a97d92bce985c8a353edfcd13067bb86efa0e724d63607",
    "ospf6-red.cfg": "3294ee5a0e76a52911ea6cdc69ad971bd8858af0640e3fc4ac249f3c2a4189ae",
    "ospf6-blue.cfg": "0bb67e5a8f8728c0a9c78380dce8c6bc8df6b11942324be54ab4c2fcb044711c",
}
ARGS_SHA = "b73833b36b3adf77f045f770052f61efa9d25c40a4bacfb479e5c29985356848"
INTERFACE_MAP = {"Eth1/1": "Ethernet0", "Loopback0": "Loopback0"}


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _translated(native: str) -> str:
    result = sonic_dell_ospfv3.to_frr(native, interface_map=INTERFACE_MAP)
    parsed = parse_frr_split(result)
    require(parse_frr_split(render_frr_split(parsed)) == parsed)
    return result


def _variant(source, **updates):
    model = sonic_dell_ospfv3.parse(source)
    (port,) = [
        item for item in model[sonic_dell_ospfv3.ROOT]["interface"] if item["name"] == "Eth1/1"
    ]
    port.update(updates)
    return _translated(sonic_dell_ospfv3.render(model))


def inputs():
    require(IMAGE == IMAGE_PIN and frr_lab.IMAGE == IMAGE_PIN)
    require(PIN["build_label"] == "master.1318746-cbd805516")
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    raw = FIXTURE.read_bytes()
    require(sha(raw) == FIXTURE_SHA)
    rows = json.loads(raw)
    red_rows = [row for row in rows if row.get("id", "").endswith("-red")]
    blue_rows = [row for row in rows if row.get("id", "").endswith("-blue")]
    require(len(red_rows) == len(blue_rows) == 1)
    require(
        all(
            row.get("feature") == "OSPFv3"
            and row.get("profile") == "dell-enterprise"
            and type(row.get("native")) is str
            for row in (red_rows[0], blue_rows[0])
        )
    )
    red_native, blue_native = red_rows[0]["native"], blue_rows[0]["native"]
    red, blue = _translated(red_native), _translated(blue_native)
    for name, source in (("red", red), ("blue", blue)):
        local = (SOURCE / f"ospf6-{name}.cfg").read_bytes()
        require(sha(local) == INTERIOR_HASHES[f"ospf6-{name}.cfg"])
        require(parse_frr_split(source) == parse_frr_split(local.decode("ascii")))

    area = _variant(blue_native, area="0.0.0.1")
    passive = _variant(blue_native, passive=True)
    # Replacing a configured area directly stopped the original trial.
    # Detach the interface from its old area before assigning its new one.
    changes = [
        ("baseline", "", blue, True),
        ("passive", "ipv6 ospf6 passive", passive, False),
        ("active", "no ipv6 ospf6 passive", blue, True),
        ("area-mismatch", "no ipv6 ospf6 area 0.0.0.0\n ipv6 ospf6 area 0.0.0.1", area, False),
        ("area-restored", "no ipv6 ospf6 area 0.0.0.1\n ipv6 ospf6 area 0.0.0.0", blue, True),
    ]
    return ["ospf6", [red, blue], changes]


def arguments():
    for name, expected in INTERIOR_HASHES.items():
        require(sha((SOURCE / name).read_bytes()) == expected)
    link_source = (BASE.parent / "link/guest.py").read_bytes()
    interior_source = (SOURCE / "guest.py").read_bytes()
    require(sha(link_source) == LINK_GUEST_SHA)
    require(sha(interior_source) == INTERIOR_HASHES["guest.py"])
    args = [
        "-I",
        "-c",
        link_source.decode("ascii"),
        interior_source.decode("ascii"),
        json.dumps(inputs(), separators=(",", ":")),
    ]
    require(sha(json.dumps(args).encode()) == ARGS_SHA)
    return args


def verify(result):
    payload = inputs()
    protocol, (red, _), changes = payload
    require(type(result) is dict and result.get("phase") == "complete")
    rows = result.get("results")
    require(type(rows) is list and len(rows) == len(changes))
    for row, (stage, command, blue, online) in zip(rows, changes, strict=True):
        require(set(row) == {"stage", "no_change_note", "carrier", "scoped", "measurements"})
        require(row["stage"] == stage and row["carrier"] == list(interior_guest.SIDES))
        require(type(row["no_change_note"]) is bool and (command or not row["no_change_note"]))
        require(
            row["measurements"]
            == {f"{side}-ipv6": "3/3" if online else "unreachable" for side in interior_guest.SIDES}
        )
        expected = {"red": red, "blue": blue}
        observed = row["scoped"]
        require(type(observed) is dict and set(observed) == set(expected))
        for side, source in expected.items():
            require(interior_guest.project(observed[side], source) == observed[side])
            parsed = parse_frr_split(observed[side])
            require(parse_frr_split(render_frr_split(parsed)) == parsed)
        for left, right in ((red, blue), (observed["red"], observed["blue"])):
            check = check_link(protocol, left, "Ethernet0", right, "Ethernet0")
            require(check["passed_offline_checks"] is online)


def run():
    args = arguments()
    result = frr_lab.execute(args, OWNER, timeout=149)
    verify(result)
    return {
        "phase": "complete",
        "image": IMAGE,
        "sha256": sha(json.dumps(args).encode()),
        "result": result,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
