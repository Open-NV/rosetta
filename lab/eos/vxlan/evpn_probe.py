"""Exercise import, export, MAC withdrawal and relocation across two isolated EOS VLANs."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, filter_readback, verify_owned_container
from lab.eos.vxlan import evpn_guest as guest
from lab.eos.vxlan import probe
from opennv_rosetta import check_device, parse, translate

SOURCE = probe.SOURCE.with_name("eos-evpn-tenants.cfg")
DIGEST = "8f2cc83f5e793c091370ac7c98760e9e2a4668f5dc04bdd6ec49a2896d1df078"
GUEST = "/tmp/rosetta-evpn"
SCRIPTS = ("wire.py", "peer.py", "evpn_wire.py", "evpn_guest.py")


def candidate(multiple=False):
    raw = (SOURCE.with_name("eos-evpn-multiple.cfg") if multiple else SOURCE).read_text()
    digest = (
        "222736ce7d28887c7999a0ece889799aeb8961e685daf6e32b645b63de0cc6ef" if multiple else DIGEST
    )
    if (
        hashlib.sha256(raw.encode()).hexdigest() != digest
        or translate("eos", parse("eos", raw)) != raw
    ):
        raise CampaignError("Unexpected EVPN configuration")
    return raw


def commands(raw):
    mode = "global"
    for line in raw.splitlines():
        if line == "!" or line.startswith(" vlan ") or line == " address-family evpn":
            if mode in ("fabric-mac", "fabric-mac130", "fabric-af"):
                yield "exit", "fabric-bgp"
                mode = "fabric-bgp"
        if line == "!":
            yield "exit", "global"
            mode = "global"
            continue
        if line.startswith("vlan "):
            mode = "vlan"
        elif line.startswith("interface "):
            mode = "interface"
        elif line.startswith("router bgp "):
            mode = "fabric-bgp"
        elif line == " vlan 120":
            mode = "fabric-mac"
        elif line == " vlan 130":
            mode = "fabric-mac130"
        elif line == " address-family evpn":
            mode = "fabric-af"
        yield line.strip(), mode


def extract(running, multiple=False):
    raw = candidate(multiple)
    wanted = [s for s in raw.splitlines() if s != "!"]
    actual, missing = filter_readback(running, wanted)
    if missing:
        raise CampaignError(f"Missing expected settings {missing}")
    # Additional targets or static flood lists change the isolation test.
    for prefix in ("route-target ", "vxlan vlan ", "vxlan flood ", "rd "):
        got = sorted(s.strip() for s in running.splitlines() if s.strip().startswith(prefix))
        want = sorted(s.strip() for s in wanted if s.strip().startswith(prefix))
        if got != want:
            raise CampaignError("Unexpected tenant settings")
    observed = "\n".join(actual) + "\n"
    result = check_device("eos", raw, readback=observed)
    if (
        result.comparison not in ("identical", "equivalent-model")
        or result.candidate.unresolved
        or result.readback.unresolved
    ):
        raise CampaignError("EVPN readback changed in translation")
    return observed


def expected_frames(phase):
    # No multicast routes or static replication peers are configured. The only
    # remote delivery path in this test is the imported unicast MAC route.
    hops = {
        "extra-targets": {120: "192.0.2.102"},
        "learned": {120: "192.0.2.102", 130: "192.0.2.100"},
        "withdraw-120": {130: "192.0.2.100"},
        "move-120": {120: "192.0.2.100", 130: "192.0.2.100"},
    }
    return [
        [vlan, i, hop, 10000 + vlan, hashlib.sha256(guest.payload(phase, vlan, i)).hexdigest()]
        for vlan, hop in hops.get(phase, {}).items()
        for i in range(3)
    ]


def verify(observed, report, multiple=False):
    if (
        set(report) != {"readback_sha256", "rounds", "exported"}
        or report["readback_sha256"] != hashlib.sha256(observed.encode()).hexdigest()
    ):
        raise ValueError("Wrong EVPN readback")
    if extract(observed, multiple) != observed:
        raise ValueError("Unrecognized readback content")
    for phase, row in zip(
        guest.EXTENDED if multiple else guest.PHASES, report["rounds"], strict=True
    ):
        expected = {
            "phase": phase,
            "updates": [hashlib.sha256(m).hexdigest() for m in guest.updates(phase)],
            "observed": expected_frames(phase),
        }
        if row != expected:
            raise ValueError(f"EVPN traffic mismatch in {phase}")
    if set(report["exported"]) != {"120", "130"}:
        raise ValueError("Missing local MAC advertisements")
    for vlan, encoded in report["exported"].items():
        guest.check_export(bytes.fromhex(encoded), int(vlan), multiple)


def install(cid):
    verify_owned_container(cid)
    directory = GUEST + "/lab/eos/vxlan"
    subprocess.run(["docker", "exec", cid, "mkdir", "-p", directory], check=True, timeout=10)
    for name in SCRIPTS:
        subprocess.run(
            [
                "docker",
                "exec",
                "-i",
                cid,
                "sh",
                "-ec",
                'umask 077 && cat > "$1"',
                "rosetta",
                directory + "/" + name,
            ],
            input=Path(__file__).with_name(name).read_bytes(),
            check=True,
            timeout=15,
        )


def run(cid, folder, multiple=False):
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 320)
    try:
        probe.prepare(cid)
        install(cid)
        cli.command("terminal length 0", "exec")
        cli.command("configure", "global")
        for command, mode in commands(candidate(multiple)):
            try:
                cli.command(command, mode, retries=6, retry_delay=5)
            except CampaignError:
                print("Failed fixed command", command, flush=True)
                raise
        cli.command("end", "exec")
        observed = extract(cli.command("show running-config", "exec"), multiple)
        (folder / "observed.cfg").write_text(observed)
        print("EVPN tenant readback matched", flush=True)
        time.sleep(10)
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
                f"import sys; sys.path.insert(0,{GUEST!r}); from lab.eos.vxlan.evpn_guest import main; main({multiple!r})",
            ],
            capture_output=True,
            text=True,
            timeout=140,
        )
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        if result.returncode or len(rows) != len(guest.EXTENDED if multiple else guest.PHASES) + 1:
            print("Completed rounds", len(rows), flush=True)
            if result.stderr:
                print(result.stderr.splitlines()[-1][:130], flush=True)
            raise CampaignError("Incomplete EVPN experiment")
        if extract(cli.command("show running-config", "exec"), multiple) != observed:
            raise CampaignError("Tenant readback changed")
        report = {
            "readback_sha256": hashlib.sha256(observed.encode()).hexdigest(),
            "rounds": rows[:-1],
            "exported": rows[-1]["exported"],
        }
        (folder / "exchange.json").write_text(json.dumps(report, indent=2) + "\n")
        verify(observed, report, multiple)
        print("EVPN import, export and forwarding matched")
    finally:
        cli.close()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    folder = Path(sys.argv[2])
    if sys.argv[1] in ("--replay", "--replay-multiple"):
        verify(
            (folder / "observed.cfg").read_text(),
            json.loads((folder / "exchange.json").read_text()),
            sys.argv[1] == "--replay-multiple",
        )
        print("All EVPN rounds and both exported client MAC routes matched")
    else:
        run(sys.argv[1], folder, folder.name == "evpn-multiple")
