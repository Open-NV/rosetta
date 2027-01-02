"""Replay partial source examples with explicit dependencies, without repairing the originals."""

import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=1)
def ledger():
    with (BASE / "inventory/case-review.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def recorded_native(platform, case_id, *, round_trip):
    (record,) = (r for r in ledger() if r["platform"] == platform and r["id"] == case_id)
    assert record["round_trip"] == round_trip and not record["special_handling"]
    cases = json.loads((BASE / record["fixture"]).read_text(encoding="utf-8"))
    (case,) = (item for item in cases if item["id"] == case_id)
    native = case["native"]
    assert hashlib.sha256(native.encode()).hexdigest() == record["native_sha256"]
    return native


def fragment(platform, case_id):
    native = recorded_native(platform, case_id, round_trip="no")
    with pytest.raises(ConfigError):
        parse(platform, native)
    return native


def complete(platform, native):
    model = parse(platform, native)
    output = translate(platform, model)
    assert parse(platform, output) == model
    audit = check_device(platform, native, readback=output)
    assert audit.comparison in {"identical", "equivalent-model"}
    assert not audit.candidate.unresolved and not audit.readback.unresolved
    return model[ROOT]


def insert_after(native, anchor, context):
    # Preserve every original command in order. Only add the explicit prerequisites.
    lines = native.splitlines(keepends=True)
    assert lines.count(anchor + "\n") == 1
    lines.insert(lines.index(anchor + "\n") + 1, context)
    return "".join(lines)


@pytest.mark.parametrize(
    "platform,case_id,vlan,port",
    [
        ("ios", "ios-static-bridge-fdb", 100, "GigabitEthernet0/1"),
        ("iosxe", "iosxe-static-fdb-entry", 100, "GigabitEthernet1/0/1"),
        ("nxos", "nxos-static-mac-entry", 120, "Ethernet1/14"),
        ("eos", "eos-static-fdb-entry", 100, "Ethernet3"),
    ],
)
def test_static_mac_needs_the_matching_vlan_and_access_port(platform, case_id, vlan, port):
    raw = fragment(platform, case_id)
    header = f"vlan {vlan}\n!\n"
    with pytest.raises(ConfigError):
        parse(platform, header + raw)
    mode = f"interface {port}\n switchport\n switchport mode access\n"
    native = header + mode + f" switchport access vlan {vlan}\n!\n" + raw
    (entry,) = complete(platform, native)["static-fdb"]["entry"]
    assert entry == {
        "vlan": vlan,
        "interface": port,
        "mac-address": "0200.0000.0120" if platform == "nxos" else "0200.0000.0010",
    }


@pytest.mark.parametrize(
    "platform,case_id", [("ios", "ios-mab-access-port"), ("iosxe", "iosxe-mab-fallback")]
)
def test_mab_and_default_radius_list(platform, case_id):
    raw = fragment(platform, case_id)
    active = "dot1x system-auth-control\n" + raw
    issue = "dot1x-default-authentication"
    assert issue in {r.code for r in check_device(platform, active).candidate.unresolved}
    native = (
        "aaa new-model\nradius server LAB-RAD\n address ipv4 192.0.2.61 auth-port 1812 acct-port 1813\n!\n"
        "aaa authentication dot1x default group radius\n" + active
    )
    config = complete(platform, native)["interfaces"]["interface"][0]["config"]
    assert config["dot1x"] == {"profile": platform, "port-control": "auto", "mab": True}
    assert (
        "dot1x-aaa-and-access-policy-review-required"
        in check_device(platform, native).candidate.issues
    )


@pytest.mark.parametrize("case_id", ["nxos-dot1x-authenticator", "nxos-dot1x-host-mode"])
def test_nexus_feature_and_authenticator_scope(case_id):
    raw = fragment("nxos", case_id)
    extras = {}
    if case_id == "nxos-dot1x-host-mode":
        raw = "dot1x system-auth-control\n" + insert_after(
            raw, "interface Ethernet1/10", " dot1x port-control auto\n dot1x pae authenticator\n"
        )
        extras["host-mode"] = "multi-auth"
    native = "feature dot1x\n" + raw
    config = complete("nxos", native)["interfaces"]["interface"][0]["config"]
    assert config["dot1x"] == {
        "profile": "nxos",
        "port-control": "auto",
        "pae": "authenticator",
        **extras,
    }


@pytest.mark.parametrize(
    "platform,case_id,port,vlans,guard",
    [
        ("iosxe", "iosxe-dhcp-snooping", "GigabitEthernet1/0/48", [120], False),
        ("iosxe", "iosxe-dhcp-snooping-alternate", "GigabitEthernet1/0/48", [10, 20], False),
        ("iosxe", "iosxe-arp-inspection-source-guard", "GigabitEthernet1/0/18", [10, 20], True),
        ("nxos", "nxos-dhcp-snooping", "Ethernet1/48", [120], False),
        ("nxos", "nxos-dai-ipsg", "Ethernet1/10", [120], True),
    ],
)
def test_snooping_and_source_guard_port_roles(platform, case_id, port, vlans, guard):
    raw = fragment(platform, case_id)
    header = "".join(f"vlan {vlan}\n!\n" for vlan in vlans)
    if guard:
        if platform == "nxos":
            header += "feature dhcp\n"
        header += "ip dhcp snooping\nip dhcp snooping vlan " + ",".join(map(str, vlans)) + "\n"
        mode = f"switchport mode access\n switchport access vlan {vlans[0]}"
    else:
        mode = "switchport mode trunk"
    indent = "  " if platform == "nxos" and guard else " "
    context = "".join(indent + line.strip() + "\n" for line in ("switchport\n" + mode).splitlines())
    native = header + insert_after(raw, f"interface {port}", context)
    protection = complete(platform, native)["l2-protection"]
    assert protection["dhcp-vlan"] == vlans
    if guard:
        assert protection["dai-vlan"] == vlans
    field = "ip-source-guard" if guard else "dhcp-trust"
    assert protection["interface"] == [{"name": port, "config": {field: True}}]


def test_eos_attachment_resolves_with_named_acl():
    raw = fragment("eos", "eos-mac-acl-binding")
    device = complete("eos", "mac access-list LAB-MAC\n   10 permit any any\n!\n" + raw)
    assert device["mac-acl"]["mac-binding"] == [
        {"interface": "Ethernet1", "access-list": "LAB-MAC", "direction": "in"}
    ]


VPN = (
    "vrf definition 25\n address-family ipv4\n exit-address-family\n"
    " address-family ipv6\n exit-address-family\n!\n"
)


def test_managed_helper_uses_service_vpn_in_interface_scope():
    raw = fragment("iosxe_sdwan", "iosxe-sdwan-service-dhcp-relay")
    native = VPN + insert_after(
        raw,
        "interface GigabitEthernet3",
        " vrf forwarding 25\n ip address 192.0.2.1 255.255.255.0\n",
    )
    (row,) = complete("iosxe_sdwan", native)["dhcp-relay"]["relay"]
    assert row["interface-vrf"] == "25" and row["servers"] == ["10.10.10.53"]


def test_managed_dhcpv6_pool_gets_vpn_from_its_interface():
    raw = fragment("iosxe_sdwan", "iosxe-sdwan-ip-dhcp6")
    native = (
        VPN
        + (
            "interface GigabitEthernet2\n vrf forwarding 25\n ipv6 address 2001:db8:25::1/64\n"
            " ipv6 dhcp server LAB-V6\n!\n"
        )
        + raw
    )
    (row,) = complete("iosxe_sdwan", native)["dhcpv6"]["server-pool"]
    assert row["service-vpn"] == "25" and row["interfaces"] == ["GigabitEthernet2"]
    assert row["dns-server"] == ["2001:db8:53::1"] and row["domain-name"] == "branch.example"


@pytest.mark.parametrize(
    "case_id,field,index",
    [
        ("iosxr-sr-mpls-isis-prefix-sid", "xr-prefix-sid", 101),
        ("iosxr-sr-mpls-isis-adjacency-sid", "adjacency-sid", 16001),
    ],
)
def test_xr_isis_segment_identifier_dependencies(case_id, field, index):
    raw = fragment("iosxr", case_id)
    header = "segment-routing global-block 16000 23999\ninterface Loopback0\n ipv4 address 192.0.2.1 255.255.255.255\n"
    port = "Loopback0"
    if field == "adjacency-sid":
        # The source uses a large index. Keep it and allocate a disjoint local range.
        port = "TenGigE0/0/0/1"
        header = "segment-routing local-block 24000 40767\n" + header
        header += f"interface {port}\n ipv4 address 198.51.100.1 255.255.255.252\n"
        raw = insert_after(raw, f" interface {port}", "  point-to-point\n")
    native = header + insert_after(
        raw,
        "router isis LAB-CORE",
        " net 49.0001.0000.0000.0101.00\n address-family ipv4 unicast\n"
        "  metric-style wide\n  segment-routing mpls sr-prefer\n",
    )
    (entry,) = complete("iosxr", native)["xr-segment"]["sid"][field]
    assert entry["instance"] == "LAB-CORE" and entry["interface"] == port
    assert entry["kind"] == "index" and entry["value"] == index


@pytest.mark.parametrize(
    "case_id,field",
    [
        ("vyos-more-isis-fast-reroute", "ti-lfa"),
        ("vyos-sr-mpls-isis-label-block", "prefix-sid"),
        ("vyos-sr-te-segment-list", "segment-list"),
    ],
)
def test_vyos_isis_process_and_interface(case_id, field):
    raw = fragment("vyos", case_id)
    native = (
        "set protocols isis net '49.0001.1920.0200.2010.00'\n"
        "set protocols isis interface 'eth1' network point-to-point\n"
    ) + raw
    (row,) = complete("vyos", native)["vyos-segment"][field]
    if field == "ti-lfa":
        assert row["interface"] == "eth1" and row["level"] == "level-2"
        assert row["node-protection"] and row["link-fallback"]
    elif field == "prefix-sid":
        assert row == {"prefix": "192.0.2.60/32", "kind": "index", "value": 60}
    else:
        assert [item["mpls-label"] for item in row["segment"]] == [16010, 16020]


@pytest.mark.parametrize("case_id", ["sonic-vxlan-tunnel", "sonic-vxlan-evpn-vlan"])
def test_sonic_vxlan_references_and_explicit_mapping_are_both_required(case_id):
    data = json.loads(fragment("sonic", case_id))
    data["VLAN"] = {"Vlan120": {"vlanid": "120"}}
    # A name containing Vlan120 cannot substitute for an actual map field.
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(data))
    mapping = data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan120"]
    assert "vlan" not in mapping
    mapping["vlan"] = "120"
    vxlan = complete("sonic", json.dumps(data))["overlays"]["vxlan"]
    (link,) = vxlan["vlan-vni"]
    assert (link["tunnel"], link["vlan"], link["vni"]) == ("vtep1", 120, 10120)
    assert ("nvo" in vxlan) == (case_id == "sonic-vxlan-evpn-vlan")


def test_ios_inbound_map_with_neighbor_and_named_policy():
    raw = fragment("ios", "ios-bgp-route-map-in")
    native = "route-map LAB-IN deny 10\n" + insert_after(
        raw, "router bgp 64512", " neighbor 192.0.2.2 remote-as 64513\n"
    )
    (peer,) = complete("ios", native)["routing"]["bgp"]["neighbor"]
    assert peer["address"] == "192.0.2.2"
    assert peer["config"] == {
        "remote-as": 64513,
        "peer-controls": {"profile": "ios", "route-map-in": "LAB-IN"},
    }


NEXUS_ISIS = (
    "feature isis\nrouter isis LAB\n net 49.0001.0000.0000.0101.00\n"
    " is-type level-2\n address-family ipv4 unicast\n"
)


@pytest.mark.parametrize("attached", [True, False])
def test_nexus_isis_level_and_interface_with_context(attached):
    if attached:
        native = NEXUS_ISIS + fragment("nxos", "nxos-isis-interface-attach")
    else:
        staged = recorded_native("nxos", "nxos-isis-level-instance", round_trip="yes")
        (process,) = complete("nxos", staged)["routing"]["isis-process"]
        assert "address-family" not in process
        native = staged + "\n address-family ipv4 unicast\n"
    (proc,) = complete("nxos", native)["routing"]["isis-process"]
    assert (proc["id"], proc["level"], proc["address-family"]) == (
        "LAB",
        "level-2-only",
        ["ipv4-unicast"],
    )
    assert proc.get("interface", []) == (
        [{"name": "Ethernet1/24", "enabled": True, "activation-family": ["ipv4"]}]
        if attached
        else []
    )


def test_nexus_bare_overload_stays_rejected_after_adding_family():
    raw = fragment("nxos", "nxos-isis-overload-bit")
    before, after = NEXUS_ISIS.split("router isis LAB\n")
    native = before + insert_after(raw, "router isis LAB", after)
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("nxos", native)
    complete("nxos", native.replace("set-overload-bit", "set-overload-bit always"))


@pytest.mark.parametrize("repair", [True, False])
def test_eos_sr_and_repair_require_explicit_isis_context(repair):
    key = "eos-isis-ti-lfa-link-protection" if repair else "eos-isis-sr-mpls"
    raw = fragment("eos", key)
    context = "   net 49.0001.0000.0000.0001.00\n"
    if not repair:
        context += "   address-family ipv4 unicast\n"
    native = "ip routing\nmpls ip\n" + insert_after(raw, "router isis LAB", context)
    if repair:
        native += "   segment-routing mpls\n"
    native += "      no shutdown\n"
    (proc,) = complete("eos", native)["routing"]["isis-process"]
    assert proc["eos-segment-routing"] == {"enabled": True}
    assert proc.get("eos-af-repair", []) == (
        [{"family": "ipv4-unicast", "scope": "both", "protection": "link-protection"}]
        if repair
        else []
    )


def test_managed_tunnel_source_interface_is_not_an_explicit_address():
    raw = fragment("iosxe_sdwan", "iosxe-sdwan-interface-tunnel-cli")
    native = (
        "vrf definition 10\n rd 64512:10\n address-family ipv4\n exit-address-family\n"
        "interface GigabitEthernet3\n vrf forwarding 10\n ip address 192.0.2.1 255.255.255.0\n"
    ) + insert_after(raw, "interface Tunnel100", " vrf forwarding 10\n")
    with pytest.raises(ConfigError, match="explicit service VRF"):
        parse("iosxe_sdwan", raw)
    ports = complete("iosxe_sdwan", native)["interfaces"]["interface"]
    tunnel = next(row["config"] for row in ports if row["name"] == "Tunnel100")
    assert tunnel["vrf"] == "10"
    assert tunnel["ip-tunnel"] == {
        "profile": "iosxe_sdwan",
        "mode": "gre-ipv4",
        "source-interface": "GigabitEthernet3",
        "destination": "198.51.100.2",
    }
