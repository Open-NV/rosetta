import pytest

from opennv_rosetta import ROOT, ConfigError, parse
from opennv_rosetta.references import check_references, require_resolved


def codes(candidate):
    return [issue.code for issue in check_references(candidate)]


def test_complete_local_reference_set_is_resolved():
    candidate = parse(
        "iosxe",
        """vrf definition CUST-A
!
ip prefix-list EXPORT seq 10 permit 192.0.2.0/24
route-map OUT permit 10
 match ip address prefix-list EXPORT
!
ip access-list extended EDGE-IN
 permit ip any any
!
router bgp 64512
 neighbor 198.51.100.2 remote-as 64513
 address-family ipv4
  neighbor 198.51.100.2 activate
  neighbor 198.51.100.2 route-map OUT out
 exit-address-family
 address-family ipv4 vrf CUST-A
  network 203.0.113.0 mask 255.255.255.0
 exit-address-family
!
interface GigabitEthernet1
 ip access-group EDGE-IN in
 vrf forwarding CUST-A
""",
    )
    assert check_references(candidate) == ()
    assert require_resolved(candidate) == candidate


def test_check_is_strict_opt_in_and_ordinary_parser_still_accepts_fragment():
    partial = parse(
        "ios",
        """router bgp 64512
 neighbor 192.0.2.2 remote-as 64513
 address-family ipv4
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 route-map EXTERNAL out
""",
    )
    assert partial[ROOT]["routing"]["bgp"]["afi-safi"]
    assert codes(partial) == ["bgp-route-map"]


def test_prefix_list_and_bgp_filter_references_are_checked():
    route_map = parse(
        "ios",
        """ip community-list 1 permit 64512:1
ip as-path access-list 10 permit ^64512$
route-map OUT permit 10
 match ip address prefix-list MISSING-PREFIX
 match community 1
 match as-path 10
""",
    )
    assert codes(route_map) == ["route-map-prefix-list"]


def test_iosxr_prefix_set_reference_is_checked():
    candidate = parse(
        "iosxr",
        """route-policy IMPORT
 if destination in UNDECLARED then
  pass
 else
  drop
 endif
end-policy
""",
    )
    assert codes(candidate) == ["route-policy-prefix-set"]


def test_acl_binding_and_bgp_policy_references_are_checked():
    candidate = parse(
        "ios",
        """router bgp 64512
 neighbor 192.0.2.2 remote-as 64513
 address-family ipv4
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 route-map NO-EXPORT out
!
interface GigabitEthernet1
 ip access-group NO-ACL in
""",
    )
    assert codes(candidate) == ["bgp-route-map", "interface-acl"]


def test_unresolved_vrf_and_ospf_process_references_are_checked():
    candidate = parse(
        "ios",
        """router bgp 64512
 address-family ipv4 vrf BLUE
  network 203.0.113.0 mask 255.255.255.0
 exit-address-family
!
router ospf 10
 network 192.0.2.0 0.0.0.255 area 0
!
interface GigabitEthernet1
 ip ospf 20 area 0
""",
    )
    assert codes(candidate) == ["bgp-vrf", "interface-ospfv2-process"]


def test_vrf_static_route_reference_and_interface_vrf_reference():
    candidate = parse(
        "ios",
        """interface GigabitEthernet1
 vrf forwarding BLUE
 ip address 192.0.2.1 255.255.255.0
!
ip route vrf GREEN 203.0.113.0 255.255.255.0 192.0.2.2
""",
    )
    assert codes(candidate) == ["interface-vrf", "static-route-vrf"]


def test_require_resolved_error_omits_referenced_values():
    secretish = "DO-NOT-ECHO-THIS-NAME"
    candidate = parse("ios", f"route-map OUT permit 10\n match ip address prefix-list {secretish}")
    with pytest.raises(ConfigError) as caught:
        require_resolved(candidate)
    assert "route-map-prefix-list" in str(caught.value)
    assert secretish not in str(caught.value)
    assert secretish not in repr(check_references(candidate))


def test_invalid_model_is_rejected_before_reference_analysis():
    candidate = parse("ios", "route-map OUT permit 10")
    candidate[ROOT]["unexpected-private-field"] = "synthetic"
    with pytest.raises(ConfigError, match="Invalid opennv-rosetta YANG data"):
        check_references(candidate)


def test_implicit_vrfs_are_selected_per_target():
    model = parse("ios", "ip route vrf mgmt 203.0.113.0 255.255.255.0 192.0.2.2\n")
    assert codes(model) == ["static-route-vrf"]
    assert require_resolved(model, implicit_vrfs=("mgmt",)) == model
    with pytest.raises(ConfigError):
        check_references(model, implicit_vrfs="mgmt")


@pytest.mark.parametrize(
    ("platform", "native", "code"),
    [
        (
            "iosxe",
            "router bgp 64512\n template peer-policy CHILD\n  route-map PARENT in\n exit-peer-policy\n",
            "bgp-template-route-map",
        ),
        (
            "eos",
            "router bgp 64512\n neighbor 192.0.2.1 remote-as 64514\n neighbor 192.0.2.1 route-map MAP out\n",
            "bgp-neighbor-route-map",
        ),
        (
            "nxos",
            "interface Ethernet1/1\n macsec keychain LAB-MKA policy LAB-POLICY\n",
            "interface-macsec-policy",
        ),
        (
            "vyos",
            "set interfaces macsec macsec0 source-interface eth0\n",
            "macsec-source-interface",
        ),
        (
            "nxos",
            "tacacs-server host 192.0.2.51\naaa group server tacacs+ LAB\n server 192.0.2.51\n use-vrf BLUE\n",
            "aaa-group-vrf",
        ),
    ],
)
def test_additional_references_are_checked_locally(platform, native, code):
    assert codes(parse(platform, native)) == [code]


def test_report_identifies_external_definitions_without_raw_configuration():
    import csv
    import io

    from tools.inventory import unresolved_examples

    rows = list(csv.DictReader(io.StringIO(unresolved_examples())))
    assert rows and all(
        set(row) == {"platform", "collection", "case", "issue", "item"} for row in rows
    )
    assert any(
        row["case"] == "iosxe-policy-inheritance-sequence"
        and row["issue"] == "bgp-template-route-map"
        for row in rows
    )
    assert all(int(row["item"]) > 0 for row in rows)
    assert "LAB-OUT" not in str(rows)
