# Counter, threshold and event examples

These examples exercise persistent intent. None establishes a counter rate,
alarm delivery time, sensor accuracy or reachability from a management network.

| Profile | Example or model | Evidence needed for deployment |
|---|---|---|
| [IOS](../fixtures/research/ios.json) | RMON delta and absolute thresholds | Resolve the MIB instance, interface index, width, wrap and sampling interval |
| [IOS XE](../fixtures/research/iosxe.json) | RMON alarm and local log event | Check both threshold transitions and event retention |
| [Managed IOS XE](../fixtures/research/iosxe_sdwan.json) | Processor free-memory low watermark | Check the Manager preview and memory budget for this router |
| [NX-OS](../fixtures/research/nxos.json) | Numeric OID alarm and local log | Verify the index after interface changes and check log delivery |
| [IOS XR](../fixtures/research/iosxr.json) | IP SLA reactions with logging or trigger actions | Verify operation type, schedule, pending target and threshold behavior |
| [EOS](../fixtures/research/eos.json) | Routed ingress and egress counter commands | Confirm ASIC support, dedicated ARP state and measured packet counts |
| [SONiC](../fixtures/research/sonic.json) | CRM route watermarks | Confirm the correct namespace, resource pool and available ASIC capacity |
| [VyOS](../fixtures/research/vyos.json) | Kernel network-event selectors and Prometheus exporter settings | Verify listeners, interface ownership, service health and scraped metrics |

## RMON

Rosetta preserves numeric alarm and event IDs, the MIB object, interval,
absolute or delta sampling, rising and falling values, optional event
references and owners. The threshold must fall below the rising value
before the next rise in this subset. Use an explicit event row for
each referenced ID when checking a complete device. Fragments can
contain unresolved references. Only local logging events are modeled.
Traps, community values and high-capacity alarms require separate handling.

See the [IOS command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/rmon/command/RMON-Sup-Com-Ref.pdf),
[IOS XE 16.6 guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/rmon/configuration/xe-16-6/rmon-xe-16-6-book/Configuring_RMON_Support.html)
and [Nexus 9000 10.6 guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/106x/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-106x/m-configuring-rmon-10x.html).
For managed routers the [qualified global command](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-global-configuration-commands.html)
sets a free-memory threshold in kilobytes. Zero is an explicit value.
The boundary examples are parser tests, never recommended settings.

## IOS XR reactions

The [Cisco 8000 7.11.x guide](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html) shows an RTT reaction
with numeric low and high values. The [command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/b-system-monitoring-cr-cisco8k/m-ip-service-level-agreement-commands-Cisco8000.html)
limits that form to jitter and loss and lists a minimum upper limit of
5000. The projection follows the narrower command reference. Confirm
a release-specific exception on the actual system before extending it.

The `iosxr-ipsla-two-operation-timeout-trigger` example uses one
`ipsla` hierarchy. Both the source operation and trigger target must
resolve in a complete candidate. The target must be able to run when
triggered. Neither administrative readiness nor operational state follows
from two matching IDs. If a reaction omits its threshold type, Rosetta
preserves the omission and reports a separate issue. It never infers
immediate activation.

## EOS

The [EOS guide](https://www.arista.com/en/um-eos/eos-ingress-and-egress-per-port-for-ipv4-and-ipv6-counters) distinguishes routed Layer 3
counters on DCS-7280SR, DCS-7280CR and DCS-7500-R from models with
default counters. Egress on the listed families needs dedicated ARP entries.
Rosetta preserves explicit `no` forms and does not add hardware prerequisites.
Run `bash lab/eos/run.sh campaign-counters` on the isolated lab image to
test CLI acceptance. A real packet-count test needs appropriate hardware.

## VyOS

The [rolling monitoring guide](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html) describes Node,
FRR, VPP and Blackbox exporters. The latter remains in the existing
`active-probes` subtree. The other three use `vyos-monitoring`. Their
configuration is explicit. Address lists, OSPF instance IDs and statistic
groups preserve selection order. A missing listen address can expose a
listener on all local addresses. Check access controls and VRF scope.
The VPP exporter requires VPP and has no configurable listen address.
Per-node statistics have an additional runtime prerequisite.

The [network-event definition](https://raw.githubusercontent.com/vyos/vyos-1x/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/service_monitoring_network_event.xml.in) names
the route, address, link, rule and neighbor selectors. The
[passive lab plan](../fixtures/captures/vyos/monitoring/candidate.set)
uses only a local loopback listener and link notification selector.
It sends no probes. Verify a scraper, link changes, log volume and
collector restart behavior separately.

Run `python -m pytest -q tests/opennv/test_monitoring_and_zones.py`
for cross-profile, reference, negative and round-trip examples.
