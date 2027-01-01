"""Start an isolated, pinned EIGRP pair and report measured behavior, including mismatches."""

import hashlib
import json
import sys
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from lab.sonic import frr_lab
from lab.sonic.rip.probe import PIN, require
from lab.sonic.split.eigrp.guest import PORTS, STEPS

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.eigrp"
SOURCES = {
    "guest.py": "6c6c653de81e89fa6af2251ecef0bf59f61d98a21f0e0830602119ac8cd6d9e0",
    "../interior/guest.py": "00f078f820da1a0575a97d92bce985c8a353edfcd13067bb86efa0e724d63607",
    "red-frr.cfg": "a67f2c51481c5d80dbe55c039336e3a78b8865dceff2448a6406fbcbe6efdfb3",
    "blue-frr.cfg": "5584626c28adec051f692ad46131b5c57d7c70a4b61b477dfdcf4352b3e563df",
}


def arguments():
    require(frr_lab.IMAGE == PIN["image_config_id"])
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    args = ["-I", "-c"]
    for file, digest in SOURCES.items():
        data = (BASE / file).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest)
        args.append(data.decode("ascii"))
    return args


def issues(report):
    require(report["phase"] == "complete" and set(report["observations"]) == set(STEPS))
    findings = []
    for name in STEPS:
        phase = report["observations"][name]
        require(phase["settled_ms"] >= 18000)
        for side, n in (("red", 1), ("blue", 2)):
            sample = phase[side]
            require(sample["repeated"] is True and sample["replies"] == 3)
            if name == "default":
                if report["interactive_default"][side] == "validation-rejected":
                    findings.append(f"default-{side}-interactive-rejected")
                if report["file_default"][side]["outcome"] == "validation-rejected":
                    findings.append(f"default-{side}-file-rejected")
            if (
                name == "explicit"
                and report.get("passive_before_network", {}).get(side) == "validation-rejected"
            ):
                findings.append(f"explicit-{side}-rejected-before-network")
            if name == "explicit" and " passive-interface Ethernet4\n" not in sample["config"]:
                findings.append(f"explicit-{side}-passive-missing")
            peers = sample["neighbors"]
            paths = sample["installed_paths"]
            require(peers["Ethernet0"] == f"203.0.113.{3 - n}")
            require(set(peers) <= set(PORTS) and paths and set(paths) <= set(PORTS))
            require(
                all(addr == f"203.0.113.{3 - n + int(port[-1])}" for port, addr in paths.items())
            )
            if not paths.items() <= peers.items():
                findings.append(f"{name}-{side}-path-without-neighbor")
            if "Ethernet4" in peers:
                require(peers["Ethernet4"] == f"203.0.113.{7 - n}")
                findings.append(f"{name}-{side}-unexpected-neighbor")
            if "Ethernet4" in paths:
                findings.append(f"{name}-{side}-unexpected-path")
            if name == "default" and " no passive-interface Ethernet0\n" not in sample["config"]:
                findings.append(f"{name}-{side}-exception-missing")
            if (
                name in ("restored", "restricted")
                and sample["config"] != (BASE / f"{side}-frr.cfg").read_text()
            ):
                findings.append(f"{name}-{side}-readback-differs")
    return findings


if __name__ == "__main__":
    result = frr_lab.execute(arguments(), OWNER, timeout=145)
    print(json.dumps(result, indent=2))
    if result.get("phase") != "complete":
        raise SystemExit(2)
    findings = issues(result)
    if findings:
        print(", ".join(findings), file=sys.stderr)
        raise SystemExit(1)
