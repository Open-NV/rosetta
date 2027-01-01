# Comparing two Ethernet switches

Use `rosetta check-pair` on two sanitized switch configurations in the same profile. The command runs offline, compares explicitly configured values and reports issue codes. Output omits addresses, device names, file paths and commands.

```sh
rosetta check-pair eos left.cfg right.cfg
rosetta check-pair nxos first.cfg second.cfg
```

For EVPN multihoming, try the [Arista EOS segment comparison](eos-vxlan.md#compare-two-switches-on-the-same-ethernet-segment) or the [Nexus segment comparison](cisco-nve.md#compare-two-nexus-switches-on-the-same-ethernet-segment). Rosetta selects the check from the configuration.

To try the MLAG and vPC examples without preparing files, run the following in the repository root.

```python
from pathlib import Path
import json

from opennv_rosetta.peer_check import check_pair

for platform in ("eos", "nxos"):
    source = Path("fixtures/hardware", platform + ".json")
    cases = {item["id"]: item["native"] for item in json.loads(source.read_text())}
    peers = [cases[f"{platform}-ethernet-pair-{side}"] for side in ("a", "b")]
    print(check_pair(platform, *peers))
```

The [EOS cases](../fixtures/hardware/eos.json) put the peer SVI on VLAN 4094. Its two addresses are in the same /30. The [NX-OS cases](../fixtures/hardware/nxos.json) use a separate management path for keepalives. Both pairs use Port-Channel100 between the switches and Port-Channel120 toward the downstream switch. Service VLANs 120 and 130 appear on both trunks. The examples assume separate service VLAN provisioning.

| Check | Scope |
| --- | --- |
| Model representation | Both halves must parse, render, reparse and resolve the modeled local references. Unrelated unsupported commands also block a pass. |
| Pair identity | Require a common domain, distinct reciprocal control addresses and the same control scope. NX-OS needs vPC and LACP features. EOS needs one IPv4 control address on each SVI in the same subnet. |
| Traffic paths | Require separate peer and downstream bundles. Compare downstream IDs and each trunk's allowed VLAN set, native VLAN and configured MTU. Each allowed downstream VLAN must appear on the peer trunk. Keep the EOS peer VLAN off downstream trunks. |
| Membership | This example profile expects at least two active-mode LACP Ethernet members on the peer link and one on each downstream bundle. Explicitly disabled members fail. The CLI has no live carrier or LACP state. |

The profile deliberately assumes symmetry. Different MTUs, passive members, native defaults, omitted lists and partial inputs need independent review. A passing `passed_pair_checks` value establishes these selected relationships. The separate device check continues to flag peer review. Inspect the actual wiring, routed keepalive reachability, STP, service VLAN existence, software compatibility and consistency checks on both switches. Test loss of one member, the peer path and the independent control path separately with measured traffic and recovery.

## Native configuration boundaries

The [Arista MLAG guide](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation) describes the inter-switch port channel, its control SVI and downstream identifiers. The typed profile accepts a domain ID, local VLAN interface, IPv4 peer address, port-channel peer link and downstream IDs 1–2000. An earlier research fixture placed the peer link and downstream binding on a single port channel. The [corrected example](../fixtures/research/eos.json) separates those roles and [negative tests](../tests/opennv/test_multichassis.py) reject overlap.

The [Nexus 9000 NX-OS 10.7(x) vPC guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_vpcs_9x.html) describes domains 1–1000 and downstream IDs 1–4096. The profile preserves explicit IPv4 keepalive endpoints and VRF, peer-link placement, and role priorities in the range 1–65535. Verify the supported role priority range on the intended release. Rosetta keeps each profile separate and rejects automatic changes to an existing multichassis policy.

## Independent EOS heartbeat and reload behavior

The `eos-mlag-routed-heartbeat-a` and `-b` [examples](../fixtures/hardware/eos.json) use an additional routed Ethernet link. The [tests](../tests/opennv/test_eos_mlag_recovery.py) compare both directions and include a named VRF. The heartbeat IP must identify the other peer's active, directly connected interface. The control subnet cannot also serve as the heartbeat subnet in this design. The VRF, mask and endpoint ownership must agree. A routed path through intermediate devices requires separate topology analysis.

The pair check compares each explicit MLAG and non-MLAG delay, including omission, and the LACP standby option. It flags an indefinite holdoff or standby mode without a positive explicit MLAG delay. The [EOS MLAG reference](https://www.arista.com/en/um-eos/eos-multi-chassis-link-aggregation) permits 0–86400 seconds or `infinity` and documents platform-dependent defaults. Rendering expands the short delay command to `reload-delay mlag`. Heartbeat delivery, dual-primary detection and convergence remain live checks.

The `eos-hw-mlag-peer-*-redundancy` records are separate, partial peer-link examples using [trunk groups](eos-spanning-tree.md#isolated-mlag-control-vlans). The paired service check still requires explicit allowed VLANs and a downstream binding. An isolated control SVI does not establish the downstream forwarding policy.

On cEOSarm-lab 4.35.8M, the [single-switch trial](../fixtures/captures/eos/mlag/trial-1.json) retained all 16 settings across five scoped reads. It used VLAN 4094, its SVI and a port-channel trunk group, a spanning-tree exception and a configured domain with a peer address, heartbeat and reload delay. No second switch was present. The [routed pair examples](../fixtures/hardware/eos.json) have separate offline checks.
