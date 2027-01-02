"""Apply the two-tenant profile in a disposable cEOS guest and measure both directions."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container  # noqa: E402
from opennv_rosetta import check_device, parse, translate  # noqa: E402

SOURCE = ROOT / "examples/eos-vxlan-tenants.cfg"
DIGEST = "5f8203063df7fb2d7b01feff55a58e769169a690e41b260d045ca45865c514c6"
REVIEWS = (
    "eos-spanning-tree-port-review-required",
    "fabric-underlay-and-forwarding-review-required",
)
PHASES = {"flood": 6, "inbound": 6, "unmapped": 0, "return": 6}


def candidate(translated=False):
    raw = SOURCE.read_text()
    if (
        hashlib.sha256(raw.encode()).hexdigest() != DIGEST
        or translate("eos", parse("eos", raw)) != raw
    ):
        raise CampaignError("Unexpected lab profile")
    if not translated:
        return raw
    nx = SOURCE.with_name("nxos-vxlan-static.cfg").read_text()
    eos = translate("eos", parse("nxos", nx))
    if (
        hashlib.sha256(eos.encode()).hexdigest()
        != "8db7bf688dc4be075905ea19d8b7de36d66c911e041d330eb2ac306ad29585e6"
        or eos != SOURCE.with_name("eos-vxlan-static.cfg").read_text()
        or translate("nxos", parse("eos", eos)) != nx
    ):
        raise CampaignError("Unexpected static VXLAN translation")
    # Only the Ethernet ports and IP routing are supplied by the local lab.
    ports = raw[raw.index("interface Ethernet1") : raw.index("interface Vxlan1")]
    return "ip routing\n" + eos.replace("interface Vxlan1", ports + "interface Vxlan1")


def extract(running, translated=False):
    """Keep only this lab's exact settings under the expected headers."""
    cfg = candidate(translated)
    blocks = {}
    parent = ""
    for line in cfg.splitlines():
        if line == "!":
            continue
        if not line.startswith(" "):
            parent = line
            blocks[line] = []
        else:
            blocks[parent].append(line.strip())
    current = None
    found = {}
    for line in running.splitlines():
        value = line.strip()
        if not value or value.startswith("!"):
            continue
        if not line.startswith(" "):
            current = value if value in blocks else None
            if current:
                if current in found:
                    raise CampaignError("Repeated lab section")
                found[current] = []
        elif current:
            if value not in blocks[current]:
                raise CampaignError("Unexpected lab setting under " + current)
            found[current].append(value)
    # EOS can suppress an explicit no shutdown when it is the default.
    # Require working traffic before counting the interface as operational.
    if translated and "no shutdown" not in found.get("interface Vxlan1", []):
        blocks["interface Vxlan1"].remove("no shutdown")
        cfg = cfg.replace(" no shutdown\n", "")
    for header, children in blocks.items():
        if header not in found or sorted(found[header]) != sorted(children):
            missing = set(children) - set(found.get(header, []))
            raise CampaignError(f"Readback mismatch at {header} missing {sorted(missing)}")
    selected = []
    for header, children in found.items():
        selected.append(header)
        selected.extend("   " + child for child in children)
        if children:
            selected.append("!")
    observed = "\n".join(selected) + "\n"
    checked = check_device("eos", cfg, readback=observed)
    if checked.comparison not in {"identical", "equivalent-model"} or any(
        not item or not item.round_trip or item.unresolved or item.issues != REVIEWS
        for item in (checked.candidate, checked.readback)
    ):
        raise CampaignError("Readback differs from the intended tenant configuration")
    return observed


def prepare(cid):
    verify_owned_container(cid)
    subprocess.run(
        [
            "docker",
            "exec",
            cid,
            "sh",
            "-ec",
            """
        test "$ROSETTA_EOS_ACCESS" = 1
        ip netns add rosetta-vxlan
        ip -n rosetta-vxlan link set lo up
        n=0
        for peer in labdata0 labaccess2 labaccess3; do
            n=$((n+1))
            test "$(cat /sys/class/net/eth$n/iflink)" = "$(cat /sys/class/net/$peer/ifindex)"
            test "$(cat /sys/class/net/eth$n/ifindex)" = "$(cat /sys/class/net/$peer/iflink)"
            ip link set "$peer" netns rosetta-vxlan
            ip -n rosetta-vxlan link set "$peer" up
        done
        ip -n rosetta-vxlan -4 addr flush dev labdata0
        ip -n rosetta-vxlan addr add 192.0.2.102/29 dev labdata0
        ip -n rosetta-vxlan addr add 192.0.2.100/29 dev labdata0
        """,
        ],
        capture_output=True,
        timeout=15,
        check=True,
    )


def configure(cli, translated):
    cfg = candidate(translated)
    cli.command("terminal length 0", "exec")
    cli.command("configure", "global")
    mode = "global"
    for line in cfg.splitlines():
        if line == "!":
            cli.command("exit", "global")
            mode = "global"
            continue
        if line.startswith("interface "):
            mode = "interface"
        if line.startswith("vlan "):
            mode = "vlan"
        cli.command(line.strip(), mode, retries=6, retry_delay=5)
    cli.command("end", "exec")
    return extract(cli.command("show running-config", "exec"), translated)


def script():
    return "\n".join(Path(__file__).with_name(name).read_text() for name in ("wire.py", "peer.py"))


def run(cid, folder, mode):
    translated = mode == "vxlan-translated"
    expected = {**PHASES, "flood": 12} if translated else PHASES
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 300)
    try:
        prepare(cid)
        observed = configure(cli, translated)
        (folder / "observed.cfg").write_text(observed)
        print("Tenant configuration matched", flush=True)
        time.sleep(12)
        verify_owned_container(cid)
        result = subprocess.run(
            [
                "docker",
                "exec",
                cid,
                "nsenter",
                "--net=/run/netns/rosetta-vxlan",
                "--",
                "python3",
                "-I",
                "-c",
                script(),
                mode,
            ],
            capture_output=True,
            text=True,
            timeout=65,
        )
        phases = {}
        for phase, record in zip(expected, result.stdout.splitlines()):
            if record != json.dumps({phase: expected[phase]}):
                raise CampaignError("Unexpected probe result")
            phases[phase] = expected[phase]
        if (
            result.returncode
            or phases != expected
            or len(result.stdout.splitlines()) != len(PHASES)
        ):
            print("completed", list(phases), flush=True)
            if result.stderr:
                print(result.stderr.splitlines()[-1][:140], flush=True)
            raise CampaignError("Failed VXLAN delivery check")
        if extract(cli.command("show running-config", "exec"), translated) != observed:
            raise CampaignError("Tenant mapping changed")
        report = {
            "received": phases,
            "readback_sha256": hashlib.sha256(observed.encode()).hexdigest(),
        }
        (folder / "exchange.json").write_text(json.dumps(report, indent=2) + "\n")
        print("Two-way delivery and isolation checks passed")
    finally:
        cli.close()


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
