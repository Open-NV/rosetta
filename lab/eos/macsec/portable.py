"""Compare fixed Cisco MKA policies with two reads of their keyless cEOS translations."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.macsec import probe
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

# Independently specify the only commands allowed to reach the guest.
CIPHER = "cipher aes256-gcm-xpn"
CASES = {
    "xe": (
        "iosxe",
        "mka policy LAB\n macsec-cipher-suite gcm-aes-xpn-256\n key-server priority 32\n",
        (CIPHER, "mka key-server priority 32"),
    ),
    "xr": (
        "iosxr",
        "macsec-policy LAB\n cipher-suite GCM-AES-XPN-256\n key-server-priority 7\n",
        (CIPHER, "mka key-server priority 7"),
    ),
    "nx-sci": (
        "nxos",
        "macsec policy LAB\n cipher-suite GCM-AES-XPN-256\n key-server-priority 96\n include-sci\n",
        (CIPHER, "mka key-server priority 96", "sci"),
    ),
    "nx-zero": (
        "nxos",
        "macsec policy LAB\n key-server-priority 0\n",
        ("mka key-server priority 0",),
    ),
    "xe-managed-rekey": (
        "iosxe_sdwan",
        "mka policy LAB\n macsec-cipher-suite gcm-aes-xpn-256\n key-server priority 10\n sak-rekey interval 600\n",
        (CIPHER, "mka key-server priority 10", "mka session rekey-period 600"),
    ),
    "xe-managed-min": (
        "iosxe_sdwan",
        "mka policy LAB\n key-server priority 11\n sak-rekey interval 30\n",
        ("mka key-server priority 11", "mka session rekey-period 30"),
    ),
    "xe-managed-max": (
        "iosxe_sdwan",
        "mka policy LAB\n key-server priority 12\n sak-rekey interval 65535\n",
        ("mka key-server priority 12", "mka session rekey-period 65535"),
    ),
}
ALLOWED = frozenset(cmd for _, _, commands in CASES.values() for cmd in commands)


def candidate(name):
    platform, text, commands = CASES[name]
    data = to_openconfig(parse(platform, text), platform=platform)
    rendered = translate("eos", from_openconfig(data, platform="eos"))
    expected = (
        "mac security\n profile LAB\n" + "".join(f"  {cmd}\n" for cmd in commands) + " !\n!\n"
    )
    if rendered != expected:
        raise ValueError("Translated commands differ from the approved profile")
    return {
        "platform": platform,
        "source": text,
        "openconfig": data,
        "target": rendered,
    }


def counts(report):
    rows = report["observations"]
    if report["complete"] is not True or report["before"] != "" or set(rows) != set(CASES):
        raise ValueError("Incomplete MACsec trial")
    passed = 0
    for name, (_, _, commands) in CASES.items():
        row = rows[name]
        expected = candidate(name)
        if row["candidate"] != expected or row["removed"] != ["", ""]:
            raise ValueError("Unexpected profile or incomplete removal")
        first, repeat = row["readback"]
        if first and first == repeat and row["outcomes"] == ["prompt"] * (2 + len(commands)):
            passed += to_openconfig(parse("eos", first), platform="eos") == expected["openconfig"]
    return passed, len(CASES)


def collect(cli, report):
    def read():
        return probe.select(cli.command("show running-config", "exec", retries=0), allowed=ALLOWED)

    def pair():
        first = read()
        time.sleep(1)
        return [first, read()]

    cli.command("terminal length 0", "exec", retries=0)
    report["before"] = read()
    if report["before"]:
        raise probe.CampaignError("Expected an unused switch")
    for name in CASES:
        checked = candidate(name)
        block = tuple(
            line.strip() for line in checked["target"].splitlines() if line.strip() != "!"
        )
        row = report["observations"][name] = {"candidate": checked}
        row["outcomes"] = probe._send(cli, block)
        row["readback"] = pair()
        if probe.configure(cli, probe.PLAN["remove"]) != ["prompt", "prompt"]:
            raise probe.CampaignError("Could not remove the profile")
        row["removed"] = pair()
        if row["removed"] != ["", ""]:
            raise probe.CampaignError("Profile remained between cases")
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab")
    probe.verify_owned_container(cid)
    report = {"complete": False, "observations": {}}
    cli = probe.CampaignCli(cid, time.monotonic() + 300)
    try:
        collect(cli, report)
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as handle:
            handle.write(json.dumps(report, indent=2) + "\n")
    return counts(report)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    print("Portable MACsec policies", run(sys.argv[1], Path(sys.argv[2])))
