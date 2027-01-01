"""Translate two fixed, synthetic Cisco configurations before testing on cEOS."""

from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

EXAMPLES = Path(__file__).resolve().parents[4] / "examples"
CASES = (
    ("iosxe", "GigabitEthernet1/0/", "access", "Ethernet3"),
    ("nxos", "Ethernet1/", "trunk", "Ethernet4"),
)


def build(phases):
    """Admit only the expected lab ports, VLANs and unicast destination."""
    plan = dict(phases)
    conversions = {}
    baseline = [cmd for _, cmd in phases["baseline"] if cmd != "exit"]
    for source, prefix, mode, port in CASES:
        native = (EXAMPLES / f"{source}-fdb-{mode}.cfg").read_text(encoding="ascii")
        doc = to_openconfig(parse(source, native), platform=source)
        names = {f"{prefix}{i}": f"Ethernet{i}" for i in range(2, 6)}
        target = from_openconfig(doc, platform="eos", interface_map=names)
        rendered = translate("eos", target)
        lines = [line.strip() for line in rendered.splitlines() if line != "!"]
        expected = f"mac address-table static 0200.0000.0010 vlan 100 interface {port}"
        if lines != [*baseline, expected] or parse("eos", rendered) != target:
            raise ValueError("Unexpected EOS static MAC translation")
        phase = mode + "-pinned"
        plan[phase] = (("global", lines[-1]),)
        conversions[phase] = {
            "platform": source,
            "source": native,
            "openconfig": doc,
            "rename": names,
            "target": rendered,
        }
    return plan, conversions


QUERIES = {
    f"show interfaces Ethernet{i} switchport": {
        "Administrative Mode": r"(?:static )?access|trunk|routed",
        "Operational Mode": r"(?:static )?access|trunk|down|routed",
        "Access Mode VLAN": r"(?:1|100|101)(?: \((?:default|vlan0*(?:1|100|101))\))?",
        "Trunking Native Mode VLAN": r"(?:1|999)(?: \((?:default|vlan0*(?:1|999))\))?",
        "Trunking VLANs Enabled": r"100,999|all|none",
    }
    for i in range(2, 6)
}


def verify_readback(state, conversions, phase):
    """Recover omitted switchport defaults from independent status, then translate back."""
    raw = "\n".join(state["config"]["lines"]) + "\n"
    observed = to_openconfig(parse("eos", raw), platform="eos", eos_switchports=state["ports"])
    conversion = conversions.get(phase, conversions["access-pinned"])
    source = conversion["platform"]
    names = {new: old for old, new in conversion["rename"].items()}
    restored = from_openconfig(observed, platform=source, interface_map=names)
    expected = conversion["source"]
    if phase not in conversions:
        expected = expected.partition("mac address-table static ")[0]
    if restored != parse(source, expected):
        raise ValueError("EOS readback does not restore the Cisco port and MAC settings")
