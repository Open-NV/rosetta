"""Run syntax checks, OSPFv3, then dual-stack IS-IS. Stop at the first mismatch."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import signal
import subprocess
import sys
import uuid
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, PIN, require
from lab.sonic.split import probe
from lab.sonic.split.interior import guest
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.interior"
DAEMONS = {"IS-IS": "isisd", "OSPFv3": "ospf6d"}
HASHES = {
    "guest.py": "00f078f820da1a0575a97d92bce985c8a353edfcd13067bb86efa0e724d63607",
    "isis-blue.cfg": "ac6e6d0848ce3d239f3b437ebd4181fe58906734c316427476ba415ca984dddb",
    "isis-red.cfg": "f7f8493ff475534a3de99bd29592b0afcb26d88ae040a085b783fc36592d1519",
    "ospf6-blue.cfg": "0bb67e5a8f8728c0a9c78380dce8c6bc8df6b11942324be54ab4c2fcb044711c",
    "ospf6-red.cfg": "3294ee5a0e76a52911ea6cdc69ad971bd8858af0640e3fc4ac249f3c2a4189ae",
    "cases.json": "22bcfd7e5aa00bf0257e73abe0333e310624432a52b2f9d6db49c0dfe68081ba",
}


def sha(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def inputs(proto):
    require(proto in guest.DAEMON)
    require(
        IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
        and IMAGE == probe.IMAGE == frr_lab.IMAGE
    )
    require(PIN["build_label"] == "master.1318746-cbd805516")
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    values = {}
    for name, expected in HASHES.items():
        value = (BASE / name).read_bytes().decode("ascii")
        require(sha(value) == expected)
        values[name] = value
    return [
        "-I",
        "-c",
        values["guest.py"],
        proto,
        *[values[f"{proto}-{side}.cfg"] for side in guest.SIDES],
    ]


def syntax():
    inputs("ospf6")
    return probe.run_profile(
        cases_path=BASE / "cases.json",
        cases_sha=HASHES["cases.json"],
        expected_count=28,
        feature_daemons=DAEMONS,
        owner=LABEL + ".syntax",
        mode="interior-frr-file-syntax-only",
    )


def check(proto, result):
    _, _, program, _, red, blue = inputs(proto)
    require(
        type(result) is dict
        and set(result)
        == {"phase", "scoped", "initial", "withdrawal", "ipv6_reapplied", "recovery"}
    )
    require(result["phase"] == "complete")
    require(type(result["scoped"]) is dict and set(result["scoped"]) == set(guest.SIDES))
    hashes = {}
    paths = {}
    for side, source in zip(guest.SIDES, [red, blue], strict=True):
        readback = result["scoped"][side]
        require(type(readback) is str and guest.project(readback, source) == readback)
        wanted = parse_frr_split(source.replace(guest.GEN, guest.TIMERS))
        parsed = parse_frr_split(readback)
        require(parsed == wanted and parse_frr_split(render_frr_split(parsed)) == parsed)
        hashes[side] = {"input": sha(source), "readback": sha(readback)}
        for af in guest.FAMILIES[proto]:
            other = guest.peer_id(side)
            paths[f"{side}-ipv{af}"] = {
                "source": guest.target(guest.NUMBERS[side], af),
                "prefix": guest.target(other, af) + ("/32" if af == 4 else "/128"),
                "via": guest.gateway(other, af),
                "dev": "Ethernet0",
                "metric": 40,
                "distance": 110 if proto == "ospf6" else 115,
            }
    for key in ("initial", "withdrawal", "recovery"):
        require(
            result[key] == dict.fromkeys(paths, "unreachable" if key == "withdrawal" else "3/3")
        )
    # The fixed Linux VM removes these two guest addresses on administrative shutdown.
    require(result["ipv6_reapplied"] == ["fe80::1", "2001:db8:100::1"])
    return {
        "protocol": proto,
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "guest_sha256": sha(program),
        "config_sha256": hashes,
        "frr": "10.7.1",
        "daemons_per_endpoint": ["zebra", "mgmtd", guest.DAEMON[proto]],
        "normal_startup": False,
        "config_db_applied": False,
        "daemon_packaged_enabled": False,
        "network": "none",
        "read_only_root": True,
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "readback_before_and_after": True,
        "link_fault": "red Ethernet0 administratively down",
        "neighbor_state_checked": "Full" if proto == "ospf6" else "Up, level 2",
        "verified_paths": paths,
        "zebra_and_kernel_checked": True,
        "probe": "ICMP echo between local loopbacks",
        "payload_bytes": 1400,
        "transit_forwarding_tested": False,
        "hardware_tested": False,
        **{key: result[key] for key in ("initial", "withdrawal", "ipv6_reapplied", "recovery")},
        "matched": True,
    }


def save(target, name, data):
    with (target / name).open("x", encoding="ascii") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def run(target):
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    dry = syntax()
    save(target, "syntax.json", dry)
    require(dry["matched"] is True)
    print("Syntax checks matched and guest removed", flush=True)
    for proto in ("ospf6", "isis"):
        result = frr_lab.execute(inputs(proto), LABEL + "." + proto, timeout=135)
        if type(result) is dict and result.get("phase") in guest.STEPS:
            save(target, proto + ".failed.json", {"phase": result["phase"]})
            raise ValueError("incomplete interior trial")
        report = check(proto, result)
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        for side in guest.SIDES:
            with (target / f"{proto}-{side}.cfg").open("x", encoding="ascii") as f:
                f.write(result["scoped"][side])
        save(target, proto + ".json", report)
        print(proto + " matched and guest removed", flush=True)


def interrupted(*_):
    raise SystemExit("Interrupted interior routing trial")


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    base = Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
    target = base / ("sonic-interior-" + uuid.uuid4().hex)
    print(target, flush=True)
    try:
        run(target)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ):
        sys.exit("Interior trial failed. Inspect the private result and isolated slot.")
