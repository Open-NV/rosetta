"""Keep the short GitHub overview in sync with offline configuration coverage."""

import csv
import io

NAMES = {
    "ios": "Cisco IOS",
    "iosxe": "Cisco IOS XE (standalone)",
    "iosxe_sdwan": "Cisco IOS XE (SD-WAN managed)",
    "nxos": "Cisco NX-OS",
    "iosxr": "Cisco IOS XR",
    "eos": "Arista EOS",
    "sonic": "SONiC",
    "vyos": "VyOS",
}
# Some inventory rows group several protocols. Name just the part represented here.
FEATURE_NAMES = {
    **{(profile, "NAT44"): "[NAT44](docs/nat44.md#platform-coverage)" for profile in NAMES},
    **{
        (profile, "STP edge protection"): "[STP port guards](docs/openconfig-stp.md)"
        for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos")
    },
    ("ios", "CDP"): "[CDP and outgoing filters](docs/cdp-filters.md)",
    ("iosxe", "CDP"): "[CDP and outgoing filters](docs/cdp-filters.md)",
    **{
        (profile, "VXLAN"): "[VXLAN](docs/eos-vxlan.md#move-static-vxlan-between-nexus-and-arista)"
        for profile in ("nxos", "eos")
    },
    ("ios", "VXLAN"): "[Campus VXLAN border and control plane](docs/ios-campus.md)",
    ("iosxe", "Application optimization"): "[AppNav-XE and WAAS](docs/appnav.md)",
    ("iosxe_sdwan", "Application optimization"): "AppQoE · [WAAS interception](docs/appnav.md)",
    ("ios", "Lossless Ethernet"): "[10G link pause](docs/ethernet-pause.md)",
    ("iosxe", "Lossless Ethernet"): "[Link pause](docs/ethernet-pause.md)",
    **{
        (p, "Route reflection"): "[Route reflection](docs/openconfig-bgp-reflection.md)"
        for p in ("ios", "iosxe", "iosxr", "nxos", "eos", "sonic", "vyos")
    },
    (
        "iosxe",
        "TLS inspection",
    ): "[TLS proxy (Manager-enrolled SD-Routing only)](docs/xe-sd-routing-scope.md)",
    ("iosxe", "GRE and IP tunnels"): "[Routed GRE and Ethernet over GRE](docs/iosxe-eogre.md)",
    ("eos", "Storage Ethernet"): "[iSCSI application priorities](docs/eos-dcbx.md)",
    ("eos", "Lossless Ethernet"): "[DCBX, ETS and priority flow control](docs/eos-dcbx.md)",
    ("eos", "Licensing"): "[MACsec license removal](docs/eos-licensing.md)",
    ("iosxe_sdwan", "Link detection"): "[Ethernet link tracking](docs/cisco-link-tracking.md)",
    ("ios", "Cisco REP"): "[Cisco REP](docs/cisco-rep.md)",
    ("iosxe", "Cisco REP"): "[Cisco REP](docs/cisco-rep.md)",
    (
        "iosxe_sdwan",
        "Private VLAN",
    ): "[Protected switchports on SM-X modules](docs/port-isolation.md)",
    ("iosxr", "Private VLAN"): "[Bridge port isolation and E-Tree](docs/xr-etree.md)",
    ("vyos", "Private VLAN"): "[Bridge port isolation and local proxy ARP](docs/port-isolation.md)",
    ("sonic", "NETCONF"): "[Optional NETCONF server startup](docs/sonic-netconf.md)",
    ("iosxe_sdwan", "Ethernet pause"): (
        "[Gigabit Ethernet pause advertisement](docs/ethernet-controls.md#ethernet-pause)"
    ),
    ("ios", "Application hosting"): "[IR800 application hosting](docs/ios-ir800.md)",
    (
        "iosxe_sdwan",
        "Cloud and security integration",
    ): "Secure internet gateway routes and backup tunnels",
    (
        "iosxe",
        "Service insertion",
    ): "[UTD traffic redirection (offline only)](docs/iosxe-utd-service.md)",
    ("ios", "LISP and fabric access"): "[LISP ingress settings](docs/lisp-itr.md)",
    ("iosxe", "LISP and fabric access"): "[LISP ingress settings](docs/lisp-itr.md)",
    (
        "iosxe_sdwan",
        "LISP and fabric access",
    ): "[LISP route advertisement](docs/sdwan-transport.md)",
    ("nxos", "LISP and fabric access"): "[Nexus 7000 LISP ingress settings](docs/lisp-itr.md)",
    ("iosxr", "LISP and fabric access"): "[ASR 9000 LISP mappings and filters](docs/xr-lisp.md)",
    ("iosxr", "Boot and upgrade"): "Firmware upgrades and line card restart settings",
    ("iosxr", "Chassis and stacking"): "Chassis power and line cards",
    ("iosxr", "IPv6 first-hop security"): "IPv6 router advertisement filtering",
    ("iosxr", "Firewall"): (
        "[ASR 9000 NAT44 TCP sequence checks and return filters](docs/iosxr-cgn-firewall.md)"
    ),
    ("nxos", "GENEVE and GRETAP"): "GENEVE hardware setting",
    ("sonic", "IPv6 first-hop security"): (
        "[Static IPv6 router advertisement and DHCPv6 filters](lab/sonic/first_hop/README.md)"
    ),
    ("sonic", "ICMP and path discovery"): "MTU and TTL exception rates",
}
START = "<!-- BEGIN OS TABLES -->"
END = "<!-- END OS TABLES -->"


def readme_tables(markdown, gaps):
    """Replace just the OS tables. Only count modeled, in-scope examples."""
    if markdown.count(START) != 1 or markdown.count(END) != 1:
        raise ValueError("Expected one marked region for README feature tables")
    before, body = markdown.split(START)
    _, after = body.split(END)
    by_system = {key: {} for key in NAMES}
    for row in csv.DictReader(io.StringIO(gaps)):
        if row["primary_case"] != "typed fragment" or row["lab_plan"] in {"-", "N"}:
            continue
        groups = by_system[row["platform"]]
        label = FEATURE_NAMES.get((row["platform"], row["feature"]), row["feature"])
        domain = row["domain"]
        if (row["platform"], row["feature"]) == ("iosxe", "Application optimization"):
            domain = "Services"
        groups.setdefault(domain, []).append(label)

    lines = [
        "| Operating system | Rosetta name | Features with examples |",
        "|---|---|---:|",
    ]
    for key, name in NAMES.items():
        count = sum(map(len, by_system[key].values()))
        lines.append(f"| {name} | `{key}` | {count} |")
    lines.extend(
        [
            "",
            "## Supported features by operating system",
            "",
            "Open a table to see what Rosetta can read and write for that OS. Each entry has at least one example that passes offline tests. Other options, translation to another OS and behavior on a device may still need testing.",
            "",
        ]
    )
    for key, name in NAMES.items():
        lines.extend(
            [
                "<details>",
                f"<summary><strong>{name}</strong></summary>",
                "",
                "| Area | Features |",
                "|---|---|",
            ]
        )
        for area, features in by_system[key].items():
            values = " · ".join(features)
            lines.append(f"| {area} | {values} |")
        lines.extend(
            [
                "",
                f"[Examples and test results for {name}](inventory/platforms/{key}.md)",
                "",
                "</details>",
                "",
            ]
        )
    return before + START + "\n" + "\n".join(lines) + END + after
