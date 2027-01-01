# Customer isolation on IOS XR Ethernet services

Two customers share an Ethernet service. Each must reach the gateway and
neither should receive the other's frames. Start with the location of the
customers. The table distinguishes the settings Rosetta preserves.

| Where the rule applies | Command and saved field | What to check |
| --- | --- | --- |
| One bridge on one router | `split-horizon group` on an attachment sets `split-horizon` to true | Select both customer ports. A single selected port can still reach an ordinary port. |
| One local circuit in an EVPN service | `etree leaf` on the attachment sets its `etree-role` | Check the remote MAC advertisements, leaf labels and the other ports on that bridge. |
| An entire bridge or EVPN instance (EVI) | `etree leaf` at that level | Eligible circuits inherit the role. If the service has a routed BVI, configure the EVI and verify the BVI remains a root. |
| All-active multihoming with route-target policy | `etree rt-leaf` under the EVI | Confirm the Ethernet segment, both peers and the import/export policies at the root and leaves. |

The [feature inventory](../inventory/platforms/iosxr.md) groups isolated
bridge members with private VLANs. Full primary, secondary, community,
promiscuous and trunk-mapping syntax remains unverified on IOS XR.

## A local bridge with two isolated customers

This is the bridge section of the saved `iosxr-etree-pair` example.
The full [configuration collection](../fixtures/research/iosxr.json)
also declares the Ethernet subinterfaces and tag rewrite rules.

```text
l2vpn
 bridge group ACCESS
  bridge-domain RETAIL
   interface TenGigE0/0/0/0.305
   interface TenGigE0/0/0/1.305
    split-horizon group
   interface TenGigE0/0/0/2.305
    split-horizon group
```

Port 0 is the uplink. Ports 1 and 2 belong to the optional group.
[The Cisco 8000 guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/l2vpn/l2vpn-config-cisco8000/layer-2-bridging-services-w/split-horizon-groups.html) describes the membership rules and
specific line cards. Check the actual group numbers with
`show l2vpn bridge-domain detail`. The optional group is 2. The native
command has no number. Pseudowires inside a VFI use group 1 automatically.

## Preserve the scope of a leaf

The same leaf command can affect one port or the entire service.
Compare these paths in the parsed device.

| Configuration context | Path inside the Rosetta device |
| --- | --- |
| Interface under a bridge domain | `xr-services / ethernet-service / etree-role` |
| Bridge domain | `xr-evpn / bridge-association / etree-role` |
| EVI | `xr-evpn / evi / etree-role` |

Rosetta reads compact and nested syntax and writes a nested section.
An ordinary port has no explicit root setting. Rosetta rejects a mixture of
per-port and inherited leaf roles on the same bridge. Review a transition
between modes as a complete change.

```python
import json
from pathlib import Path
from opennv_rosetta import ROOT, parse, translate

examples = json.loads(Path("fixtures/research/iosxr.json").read_text())
raw = next(row["native"] for row in examples if row["id"] == "iosxr-etree-mixed")
model = parse("iosxr", raw)
ports = model[ROOT]["xr-services"]["ethernet-service"]
print([(p["interface"], p.get("etree-role")) for p in ports])
assert parse("iosxr", translate("iosxr", model)) == model
```

```text
[('TenGigE0/0/0/0.305', None), ('TenGigE0/0/0/1.305', 'leaf'), ('TenGigE0/0/0/2.305', 'leaf')]
```

Cisco describes the [per-attachment procedure and route-target design](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/evpn/evpn-config-cisco8000/wrapper-evpn-e-tree-for-evpn-e-lan/e-tree-implementation-scenarios.html),
[instance and bridge roles including IRB](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/25xx/configuration/guide/b-l2vpn-cg-ncs5500-25xx/m-configure-evpn-irb-ncs5500.html) and
[command modes and release history](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/vpn/b-ncs5500-vpn-cli-reference/m-evpn-commands.html) separately. Check platform
support before combining these examples. The NCS 5500 guide excludes
NCS57 line cards for the cited design.

## What the hardware lab still needs to prove

All examples here are documentation-based. The [hardware plans](../fixtures/hardware/iosxr.json)
include local spokes, remote leaf sites and a routed gateway.

1. With ordinary ports, verify that test frames pass in both directions.
2. Select one customer and then both. Test learned unicast, unknown unicast,
   multicast and broadcast separately, including traffic toward the uplink.
3. On EVPN peers, inspect leaf MAC attributes and labels. For a mixed service,
   verify unknown unicast suppression. Check gateway reachability with IRB.
4. Withdraw a MAC, fail one peer, restore it and repeat. Remove isolation
   from one port and verify restored connectivity. Keep sanitized
   configurations and packet counts for each step.

Run `python -m pytest -q tests/opennv/test_xr_etree.py` to check saved
configurations and rejection cases without a router.
