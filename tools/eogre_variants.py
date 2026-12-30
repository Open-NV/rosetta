"""Offline EoGRE variation checks. Do not apply these synthetic cases to a router."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from opennv_rosetta import ConfigError, iosxe_eogre

EXAMPLES = Path(__file__).resolve().parents[1] / "fixtures/supplements/iosxe-eogre.json"


def check(vlans=range(1, 4095)):
    """Vary each VLAN independently of interface, transport, key and source."""
    cases = json.loads(EXAMPLES.read_bytes())["cases"]
    if len(cases) != 16 or len({row["id"] for row in cases}) != 16:
        raise ValueError("Expected 16 independent stored EoGRE cases")
    totals = Counter()
    digest = hashlib.sha256()
    for index, vlan in enumerate(vlans):
        if type(vlan) is not int or not 1 <= vlan <= 4094:
            raise ValueError("Expected an in-range integer VLAN")
        case = cases[index % len(cases)]
        expected = deepcopy(case["expected"])
        target = expected[iosxe_eogre.ROOT]
        # Cycle identifiers on a different cadence from the 16 source forms.
        tid = (1, 65535, 217)[index % 3]
        key = (1, 65535, 65536, 2147483648, 4294967295)[index % 5]
        target.update({"tunnel-id": tid, "vlan-id": vlan, "tunnel-key": key})
        lines = case["native"].splitlines()
        lines[0] = f"interface Tunnel{tid}"
        lines[-2:] = [f" tunnel key {key}", f" tunnel vlan {vlan}"]
        canonical = "\n".join([*lines, ""])
        lines[0] = f"interface tunnel {tid}"
        lines[-4], lines[-3] = lines[-3], lines[-4].replace("Loopback2", "loopback 2")
        alternate = "\r\n".join([*lines, ""])
        for name, native in (("canonical", canonical), ("alternate", alternate)):
            parsed = iosxe_eogre.parse(native)
            if parsed != expected or iosxe_eogre.render(parsed) != canonical:
                raise ValueError(f"EoGRE mismatch for VLAN {vlan} in {name}")
            totals[name] += 1
            digest.update(native.encode("ascii") + b"\0")
        for name, native in (
            ("second-vlan", canonical + f" tunnel vlan {vlan % 4094 + 1}\n"),
            ("routed-mode", canonical.replace("mode ethernet gre", "mode gre")),
            ("second-header", canonical + "interface Tunnel48\n"),
        ):
            try:
                iosxe_eogre.parse(native)
            except ConfigError:
                totals[name] += 1
                digest.update(native.encode("ascii") + b"\0")
            else:
                raise ValueError(f"Expected rejection for VLAN {vlan} in {name}")
    return {
        "scope": "Independent offline fragments only",
        "checks": sum(totals.values()),
        "round_trips": totals["canonical"] + totals["alternate"],
        "rejected": sum(totals[k] for k in ("second-vlan", "routed-mode", "second-header")),
        "by_form": dict(totals),
        "native_stream_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
