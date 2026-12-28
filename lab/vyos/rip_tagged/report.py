"""Host-only evidence for the Ethernet VLAN 217 RIPv2 trial."""

from __future__ import annotations

from lab.vyos.rip import report
from lab.vyos.rip_tagged import bundle, probe


def evidence(scratch, code):
    result, readback = report.evidence(scratch, code, package=bundle, profile=probe)
    result["schema"] = "opennv-vyos-ripv2-vlan/v1"
    result["topology"] = (
        "One guest with eth0.217 and a synthetic peer on eth1.217 in an isolated namespace"
    )
    result["planned_vlan"] = 217
    result["physical_wire_capture"] = False
    return result, readback


if __name__ == "__main__":
    raise SystemExit(report.main(evidence))
