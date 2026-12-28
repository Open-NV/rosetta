"""Project only fixed milestones after verifying the six-port trial archive."""

from lab.vyos.rip import report
from lab.vyos.rip_guard import bundle, probe


def evidence(scratch, code):
    result, readback = report.evidence(scratch, code, package=bundle, profile=probe)
    result["schema"] = "opennv-vyos-ripv2-passive-guard/v1"
    result["topology"] = "Isolated Ethernet pairs eth0/eth1, eth2/eth4 and eth3/eth5 in one guest"
    if code == 0:
        result["observations"].update(
            both_passive_routes_selected_before_guard=True,
            both_passive_routes_withdrawn_before_guard=True,
            guarded_announcements_per_port=4,
            guarded_absence_samples_per_port=12,
        )
    return result, readback


if __name__ == "__main__":
    raise SystemExit(report.main(evidence))
