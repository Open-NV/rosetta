# Resource profiles and alerts

Use these inputs for offline comparison. Every resource declaration requires
review in `check_device` even if the saved candidate and readback agree. The
[hardware fixtures](../fixtures/hardware/) record expected platform scope,
source, assumptions and lab checks. Their alternatives can be mutually
exclusive. Never concatenate the files or test a capacity limit on live traffic.

## Interpreting a change

The fragment below represents one static egress allocation example.

```python
from opennv_rosetta import check_device, parse, translate
from opennv_rosetta.resource_controls import physical_entries

candidate = """hardware access-list tcam region e-racl 256
hardware access-list tcam region egr-l2-qos 256
"""
model = parse("nxos", candidate)
data = model["opennv-rosetta:device"]["resource-controls"]
assert physical_entries(data["egress-region"]) == 768
assert parse("nxos", translate("nxos", model)) == model
result = check_device("nxos", candidate, readback=candidate)
assert not result.passed_offline_checks
```

The egress IPv4 router ACL takes one slice in this model. The QoS allocation
takes two. The [10.7(x) ACL guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-ip-acls.html)
describes four 256-entry slices and a minimum egress supervisor allocation.
Rosetta reserves at least one slice for that allocation and checks the sum
of the explicitly selected regions. The [QoS guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/qos/cisco-n9000-series-nx-os-quality-of-service-configuration-guide-release-10-7-x.pdf#page=72)
distinguishes single-width `e-qos-lite` from double-width QoS. Other
allocations, platform defaults, label space and existing ACLs can still
prevent the change. Confirm active regions, sizes and slice ownership on
the exact ASIC. Do not use this calculation on dynamic TCAM or template-only
systems such as NFE2. The renderer preserves declaration order and cannot
plan an intermediate allocation or ensure capacity during a transition.

The [Nexus routing templates](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-ipv4-93x.pdf#page=21) select a separate host and route
allocation mode. Confirm the model-specific template table. For dual-stack
host scale, check both ARP and IPv6 neighbor use, exclude border gateways and
verify save and reload requirements. The 9200 does not support the IPv4
LPM-heavy mode in this guide.

## Platform boundaries

| Profile | Data represented | Required checks |
|---|---|---|
| [IOS](../fixtures/hardware/ios.json) | One [3750-X SDM preference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst3750x_3560x/software/release/15-0_2_se/configuration/guide/3750x_cg/swsdm.html), including the dual-stack choices | Confirm every stack member and license. LAN Base excludes the routing choices even if CLI help lists them. |
| [Autonomous XE](../fixtures/hardware/iosxe.json) | [Catalyst 9500 standard template](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9500/software/release/17-13/configuration_guide/sys_mgmt/b_1713_sys_mgmt_9500_cg/configuring_sdm_templates.html) for core, distribution or NAT | Check the SKU and Network Advantage for NAT. C9500X has the standard core option and a distinct custom allocation workflow. |
| [Managed XE](../fixtures/hardware/iosxe_sdwan.json) | [QFP utilization monitor](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html) as a raw value from 0 through 65535 | Confirm the effective units, particularly for 50 through 90. Compare Manager preview, installed configuration and alarms. This setting reserves no forwarding resources. |
| [IOS XR](../fixtures/hardware/iosxr.json) | One [8000 LPM mode](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/m-cisco-express-forwarding-commands.pdf#page=25) or location-specific [NCS 5500 common ACL keys](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/access-list-commands.html) | Check line cards, release, reload and classifier trade-offs. The examples permit only the two documented qualifier sequences. A different qualifier can change which rules reach hardware. |
| [EOS](../fixtures/hardware/eos.json) | [Copy a default profile](https://www.arista.com/assets/data/pdf/user-manual/EOS-User-Manual.pdf#page=2847) or set [Strata IFP/EFP capacity alerts](https://www.arista.com/en/um-eos/eos-system-event-logging) | Copy and activation are separate. The alert profile changes logging. Zero suppresses warnings and lower severities for a slice. Check the actual table, slice and alert delivery. |
| [SONiC](../fixtures/hardware/sonic.json) | Existing CONFIG_DB CRM thresholds remain separate from the CLI profiles | Observe resource usage and notification behavior on an ASIC. A stored percentage alone gives no indication of table size. |
| [VyOS](../fixtures/research/vyos.json) | [Connection tracking](https://docs.vyos.io/en/rolling/configuration/system/conntrack.html) table limit, bucket count and expectation limit | Size against available memory and concurrent flows. Buckets index entries and need not equal the connection limit. Verify kernel and post-boot behavior. |

EOS slice IDs 0 through 15, warning levels 91 through 99 or zero,
and the restricted profile name format are parser limits. Check actual
availability for each chipset. The XR location subset uses numeric rack
and slot with CPU0. Review 8000 full-scale support by hardware revision
and software release, particularly for 8700 K100. Exclude unsupported
devices such as the 8010 from a route-scale trial.

For Cisco 8000, the [permit statistics profile](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/ip-addresses/b-ip-addresses-cr-8k/access-list-commands.pdf#page=30) can require a restart and affect FlowSpec drop counters on Q100 and Q200 systems or MPLS accounting. Rosetta preserves both `hw-module profile stats acl-permit` and its explicit `no` form. The checker flags the [conflict with bridged IP filters](ipv6-first-hop-security.md#what-to-check). No profile change or restart is executed.

The [isolated VyOS trial](../lab/vyos/README.md#connection-tracking-sizes)
on 2026.12.24-0014 rolling reproduced a 196,608 entry limit, 49,152 hash buckets
and 3,072 expectation entries as stored configuration. The trial did not
measure connection capacity.

## Qualification procedure

1. Record SKU, release, ASIC, slots, active templates, requested templates,
   entitlement and resource occupancy in both address families. Confirm
   independent management access and a tested rollback path.
2. Review each change in isolation. Record every omitted or reserved
   allocation. Check whether saving and reloading are required and whether
   changing a profile affects traffic, installed classifiers or other slots.
3. In a maintenance lab, verify the active state separately from the saved
   configuration. Use bounded positive and negative traffic checks for
   installed routes and filters. Monitor warnings, drops and memory pressure.
4. Restore the prior profile and verify recovery, including policy behavior
   and resource allocation. Keep the sanitized evidence specific to that
   release and chassis.

[Automated cases](../tests/opennv/test_resource_controls.py) cover numeric
boundaries, incompatible modes, duplicate keys, slices, partial inputs and
cross-platform rendering. The tests perform no hardware changes.
