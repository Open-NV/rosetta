# How many equal-cost OSPF routes can a router use?

With two Ethernet links of the same cost, reducing the OSPFv2 limit on one router from two paths to one removed one next hop on that router. Its peer kept both. Restoring the limit brought the second path back in the [SONiC FRR trial](../fixtures/captures/ospf-paths/sonic-1.json). All 18 test pings returned after the routes settled.

## Keep limits in their routing table

This Nexus example allows four next hops in the default table and two in one VRF.

```text
feature ospf
router ospf LAB
 router-id 192.0.2.27
 maximum-paths 4
 vrf BLUE
  router-id 192.0.2.28
  maximum-paths 2
```

Rosetta keeps the parent value under `ospfv2-process → path-limit`. Each nested `ospf-path-vrf` entry has its own name, optional router ID and limit. The same VRF on another process is independent. For IOS, IOS XE and EOS the VRF is part of the process header. Explicit limits retain the source platform. Omitting a setting leaves its value unspecified.

| Profile | Command in its OSPF context | What the example assumes |
| --- | --- | --- |
| [Cisco IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/iproute_pi/command/iri-cr-book/iri-cr-a1.html) | `maximum-paths 4` | Rosetta covers 1–16. The release and hardware determine the actual maximum. |
| [Standalone IOS XE](ospfv2-convergence.md#autonomous-ios-xe-equal-cost-routes) | `maximum-paths 4` | The existing 17.18 profile preserves the hyphenated spelling and its 1–16 range. |
| [Catalyst 9200 IOS XE 26.x](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9200/software/release/26-x/command_reference/b_26x_9200_cr/ip_routing_commands.html) | `maximum paths 4` | The command reference prints this two-word form with 1–32. Check the exact image. Rosetta rejects both forms in the same process. |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ospf-commands.html) | Unverified | This profile rejects both forms pending qualification and a Manager preview. A RIP or transport limit does not establish OSPF support. |
| [NX-OS, Nexus 9000 10.6](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_ospfv2.html) | `maximum-paths 4` | 1–16. Enable OSPF and verify the VRF and router ID. |
| [IOS XR, NCS 5500](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/routing/b-ncs5500-routing-cli-reference/b-ncs5500-routing-cli-reference_chapter_010.html) | `maximum paths 4` | 1–64 in this reference. Check lower hardware limits and plan for possible packet loss when changing the number of paths. |
| [Arista EOS](https://www.arista.com/en/um-eos/eos-open-shortest-path-first-version-2) | `maximum-paths 4` | The documented maximum varies by ASIC. Rosetta accepts 1–128 and flags the hardware check. |
| [VyOS](https://docs.vyos.io/en/1.5/configuration/protocols/ospf.html) | `set protocols ospf maximum-paths 4` | 1–64. Check the routing daemon's compiled limit. The router ID uses a separate `parameters` path. |
| [SONiC with separate FRR files](https://docs.frrouting.org/en/stable-10.7/ospfd.html) | `maximum-paths 4` | FRR accepts 1–64 subject to build options. The [separate file adapter](frr-split.md) requires a router ID and an interface area. Native CONFIG_DB delivery and startup remain open. |

## Reproduce the tests

Use local files for parsing, rendering and comparing configured values.

```sh
python -m tools.replay_snippets --feature 'ECMP and hashing' --feature OSPFv2
rosetta parse-sonic-frr-routing lab/sonic/split/ospf/red.cfg > red.json
rosetta translate-sonic-frr-routing red.json
```

For live checks, first prepare the [verified local images](../lab/README.md#parallel-lab-batches). Preview all three guests together. Remove `--plan` to run the checks. The scheduler starts them together when memory and CPU allow, and otherwise starts the next guest as capacity becomes available.

```sh
python -m lab.batch --eos ospf-paths --vyos ospfpaths --sonic-ospf-paths --plan
```

The [capture record](../fixtures/captures/ospf-paths/provenance.json) ties each attempt to its runner, image and start and finish times. The live tests used isolated guests and synthetic addresses.

### Arista EOS

The first cEOS run stopped when the running configuration included an unexpected setting. The second timed out on the initial read. The [third run](../fixtures/captures/ospf-paths/eos-3.json) waited 12 seconds for startup and compared only the process, VRF, router ID and path limit. It checked 2, 1, 4, 12, 16, 32, 64 and 128 in the default table and LAB27, then removed the setting and process. Both reads agreed at all 21 checkpoints. The lab checked running configuration only. It did not install 128 next hops, test hardware capacity or reboot the switch.

### SONiC FRR

The [red](../lab/sonic/split/ospf/red.cfg) and [blue](../lab/sonic/split/ospf/blue.cfg) routers ran as separate network namespaces inside a single SONiC VS guest. Both Ethernet links started with cost 10. Each endpoint advertised its own loopback passively. The check compared the FRR routing table and the Linux forwarding entry for the remote loopback before and after three echo requests in each direction. The test measures reachability after convergence. It does not establish load sharing, uninterrupted traffic during a change or performance on a switch ASIC.

The [second run](../fixtures/captures/ospf-paths/sonic-2.json) stopped on a command response. The [third](../fixtures/captures/ospf-paths/sonic-3.json) timed out during the first stage. In the [fourth run](../fixtures/captures/ospf-paths/sonic-4.json) FRR reported no changes to commit after each cost edit. We checked the running interface cost independently. Both route tables agreed with the new cost.

| Red router | Maximum paths | Ethernet0 cost | Next hops to blue |
| --- | ---: | ---: | --- |
| Start | 2 | 10 | Ethernet0 and Ethernet4 |
| Lower the limit | 1 | 10 | Ethernet0 |
| Make Ethernet0 more expensive | 1 | 40 | Ethernet4 |
| Raise the limit | 2 | 40 | Ethernet4 |
| Restore equal costs | 2 | 10 | Ethernet0 and Ethernet4 |

Ethernet4 cost 10 throughout. Blue retained both paths back to red. All 30 pings returned after the routes settled. A [repeat with the batch runner](../fixtures/captures/ospf-paths/sonic-5.json) returned the same results in a fresh guest. Another build could select a different link when both cost the same.

### VyOS

The [live ISO trial](../fixtures/captures/ospf-paths/vyos-1.json) matched five of six checks. VyOS and FRR both showed 2, 1, 4 and 64. Removing the limit left the router ID and removed the explicit limit from both views. The lab used no peers, so we do not know how many next hops this build installs.

Deleting the OSPF process left one [extra line](../lab/vyos/ospfpaths/observed-cleanup.set) compared with the starting configuration. Rosetta preserves the bare `set protocols` as `vyos-empty-protocols` and flags it for review. It does not enable a protocol. Inspect any other protocols on the device before cleanup. The final comparison covered VyOS configuration only.
