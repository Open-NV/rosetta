"""Compare same-link RIP advertisements to two control prefixes for each family."""

import argparse
import hashlib
import json
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.horizon import guest
from lab.sonic.rip.partner.run import HASHES
from lab.sonic.rip.probe import IMAGE, PIN, require

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.rip.horizon"
DIGESTS = {
    "../partner/peer.py": HASHES["peer.py"],
    "../partner/guest.py": HASHES["guest.py"],
    "guest.py": "cdc1b85cd2ec8ab8bf1b89b82a5f6ad0c9c444a52b7e36b284a3eed08f370fc0",
    "peer.py": "dfd61013b4d5f23d50325c7eece43073eba6ced1acb746d97650b731573bae78",
    "base.cfg": "b81a82b71f0744eeaf32436028c043dce152052e328c117836f4b7a389e70dca",
}
# Column order is IPv4, IPv6. 0 represents omission in an otherwise full update.
EXPECT = {"baseline": (0, 0), "poison4": (16, 2), "poison6": (2, 16), "restored": (0, 0)}


def source(name):
    data = (BASE / name).read_bytes()
    require(hashlib.sha256(data).hexdigest() == DIGESTS[name])
    return data.decode("ascii")


# In FRR 10.7, negating the full poison command has different effects per family.
REMOVE = {
    "baseline": (),
    "both": (guest.V4 + " poisoned-reverse", guest.V6 + " poisoned-reverse"),
    "negated": ("no " + guest.V4 + " poisoned-reverse", "no " + guest.V6 + " poisoned-reverse"),
    "restored": (guest.V4, guest.V6),
}
REMOVE_EXPECT = {"baseline": (0, 0), "both": (16, 16), "negated": (0, 2), "restored": (0, 0)}


def args(*, remove=False):
    def load(module, script):
        original = source("../partner/" + script)
        worker = f"exec({source(script)!r})\n"
        if remove and script == "guest.py":
            # Reuse the pinned guest and its fixed command readback allowlist.
            worker = (
                "import json\n"
                'guest = types.ModuleType("guest")\n'
                f"exec({source(script)!r}, vars(guest))\n"
                f"guest.MODES = {REMOVE!r}\n"
                "print(json.dumps(guest.main()))\n"
            )
        return (
            "import sys, types\n"
            f'm = sys.modules["{module}"] = types.ModuleType("{module}")\n'
            f"exec({original!r}, vars(m))\n" + worker
        )

    return ["-I", "-c", load("partner", "guest.py"), source("base.cfg"), load("link", "peer.py")]


def verify(report, *, remove=False):
    """Verify all samples, including both controls and rollback to defaults."""
    from opennv_rosetta.sonic_frr_rip import parse, render

    require(set(report) == {"phase", "before", "after", "phases"})
    plan = REMOVE if remove else guest.MODES
    expected_modes = REMOVE_EXPECT if remove else EXPECT
    require(report["phase"] == "complete" and list(report["phases"]) == list(expected_modes))
    require(all(type(report[k]) is int and report[k] == 0 for k in ("before", "after")))
    base = source("base.cfg")
    count = 0
    for name, modes in expected_modes.items():
        row = report["phases"][name]
        require(set(row) == {"reads", "routes", "metrics", "no_change_notes"})
        require(type(row["no_change_notes"]) is int and 0 <= row["no_change_notes"] <= 4)
        # Bits 0 and 2 are the two allowed partner routes. Bits 1 and 3 must be absent.
        require(row["routes"] == [5, 5] and all(type(v) is int for v in row["routes"]))
        require(set(row["metrics"]) == {"ipv4", "ipv6"})
        for family, expected in zip(("ipv4", "ipv6"), modes, strict=True):
            values = row["metrics"][family]
            require(isinstance(values, list) and 3 <= len(values) <= 32)
            require(all(type(value) is int and value == expected for value in values))
            count += len(values)
        before, after = row["reads"]
        require(before == after and guest.project(before, base) == before)
        edits = plan[name]
        desired = base
        if edits:
            desired += "!\ninterface Ethernet0\n" + "".join(f" {cmd}\n" for cmd in edits)
        requested = parse(desired)
        require(parse(render(requested)) == requested)
        # FRR removes the two explicit positive defaults after the last change.
        wanted = parse(base) if name == "restored" else requested
        if name == "negated":
            wanted = parse(base + "!\ninterface Ethernet0\n no ipv6 ripng split-horizon\n")
        require(parse(before) == wanted)
    return count


def provenance(report, *, remove=False):
    return {
        "image": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "build": PIN["build_label"],
        "frr": "10.7.1",
        "inputs_sha256": DIGESTS,
        "changes": REMOVE if remove else guest.MODES,
        "complete_updates": verify(report, remove=remove),
        "network": "none",
        "packaged_rip_enabled": False,
        "normal_startup": False,
        "config_db_applied": False,
        "forwarding_tested": False,
        "removed": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--remove-poison", action="store_true")
    options = parser.parse_args()
    folder = options.output
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = frr_lab.execute(args(remove=options.remove_poison), LABEL, timeout=143)
    meta = provenance(report, remove=options.remove_poison)
    for name, value in (("observations", report), ("provenance", meta)):
        (folder / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")
    print(f"Verified {meta['complete_updates']} dual-stack RIP updates across four stages")


if __name__ == "__main__":
    main()
