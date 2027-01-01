"""Compare the fixed, isolated neighbor trial with an IOS XE to EOS conversion."""

import hashlib
import json
from pathlib import Path

from lab.eos.campaign.run import get_case_set
from lab.eos.isis.invoke import NAME
from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

EXAMPLES = Path(__file__).resolve().parents[3] / "examples/isis"
RENAME = {"GigabitEthernet1": "Ethernet1"}


def plan():
    """Match the generated configuration to the approved commands before launching a guest."""
    source = (EXAMPLES / "iosxe.cfg").read_text()
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    target = from_openconfig(data, platform="eos", interface_map=RENAME)
    rendered = translate("eos", target)
    _, cases, _ = get_case_set(NAME)
    commands = [[step["command"] for step in case["steps"]] for case in cases]
    process, link = commands
    if process[:2] != ["configure", "ip routing"] or link[0] != "configure":
        raise ValueError("Unexpected EOS lab prerequisites")
    # The fixed plan configures the process before the port, and IP before IS-IS.
    applied = "\n".join(
        [process[2], *(" " + s for s in process[3:]), link[1], *(" " + s for s in link[2:])]
    )
    if parse("eos", applied) != target or parse("eos", rendered) != target:
        raise ValueError("IS-IS migration does not match the isolated lab plan")
    return {
        "source": source,
        "openconfig": data,
        "interface_map": RENAME,
        "target": rendered,
        "prerequisites": ["ip routing"],
        "lab_commands": commands,
    }


def replay(config, peer):
    """Reconstruct the IOS XE input from the actual EOS readback with the peer evidence attached."""
    saved = json.loads(config.read_bytes())
    observed = json.loads(peer.read_bytes())
    result = plan()
    if (
        saved["case_set_id"] != NAME
        or observed["case_set_id"] != NAME
        or observed["config_sha256"] != hashlib.sha256(config.read_bytes()).hexdigest()
        or saved["network_mode"] != "none"
        or observed["network_mode"] != "none"
        or [row["status"] for row in saved["cases"]] != ["passed", "passed"]
    ):
        raise ValueError("Unexpected or incomplete IS-IS trial")
    if (
        [[c["command"] for c in case["commands"]] for case in saved["cases"]]
        != [[*commands, "end"] for commands in result["lab_commands"]]
        or any(c["status"] != "accepted" for case in saved["cases"] for c in case["commands"])
        or saved["raw_cli_output_retained"] is not False
        or observed["raw_cli_retained"] is not False
        or observed["data_forwarding_asserted"] is not False
        or observed["peer_namespace"] != "rosetta-peer"
        or observed["worker_sha256"]
        != hashlib.sha256(Path(__file__).with_name("peer_worker.py").read_bytes()).hexdigest()
    ):
        raise ValueError("IS-IS trial does not match the fixed commands and peer")
    native = "\n".join(line for case in saved["cases"] for line in case["readback"]) + "\n"
    device = parse("eos", native)
    if device[ROOT].pop("system") != {"config": {"ipv4-routing": True}} or device != parse(
        "eos", result["target"]
    ):
        raise ValueError("EOS readback differs from translated settings")
    data = to_openconfig(device, platform="eos")
    restored = from_openconfig(
        data, platform="iosxe", interface_map={v: k for k, v in RENAME.items()}
    )
    if restored != parse("iosxe", result["source"]):
        raise ValueError("IOS XE routing intent changed after readback")
    if observed["checks"] != {
        "level": 2,
        "interface": "Ethernet1",
        "peer_system_id": "0000.0000.0102",
        "peer_hold_seconds": 9,
        "eos_three_way": ["down", "up"],
        "eos_neighbor_up": [False, True, True, False],
        "carrier_up_at_silence_and_after_expiry": True,
    }:
        raise ValueError("Unexpected adjacency transitions")
    return {**result, "readback": native, "restored": translate("iosxe", restored)}


if __name__ == "__main__":
    print(json.dumps(plan(), indent=2))
