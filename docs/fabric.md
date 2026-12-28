# Ethernet fabric qualification

Rosetta keeps BGP session settings, EVPN families, local forwarding objects and observations separate. A readback can confirm a value in the running configuration of one guest. It cannot demonstrate that a remote host learned a MAC, that a designated forwarder was elected, or that a switch encrypted or forwarded a packet.

## Selecting a model

| Source | Scope and dependencies |
|---|---|
| [Autonomous IOS XE](cisco-nve.md) | The [IOS XE 17.x EVPN guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/mpls/b-mpls/m-evpn-over-mpls.html) shows a flat BGP neighbor, a separate L2VPN EVPN family and a BDI with a gateway MAC and VLAN. Managed cEdge has a different profile. |
| [NX-OS](cisco-nve.md) | [Nexus 9000 EVPN](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/vxlan/cisco-nexus-9000-series-nx-os-vxlan-configuration-guide-release-106x/m_configuring_vxlan_bgp_evpn.html) uses separate global and neighbor family selectors. Keep the source loopback, NVE member, VLAN association, anycast MAC and SVI consistent. |
| [IOS XR](xr-evpn.md) | A neighbor family can carry route policies. EVI and bridge associations stay separate from those policies. [ASR 9000 IRB](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/l2vpn/configuration/guide/b-l2vpn-cg-asr9000-711x/configure-evpn-irb.html) shows short dotted MAC fields on a BVI. Rosetta pads each to four hex digits. |
| [Arista EOS](eos-vxlan.md) | The EVPN address family activates peers. VLAN sections under BGP specify MAC-VRF route distinguishers, targets and redistribution. A static replication list is distinct from peer-learned flood state. |
| [SONiC VXLAN](sonic-vxlan.md) and [global settings](sonic-fabric.md) | The typed VLAN map resolves a VTEP and a VLAN. A CONFIG_DB load does not exercise a tunnel manager, FRR or an ASIC. |
| [VyOS](vyos-vxlan.md) | The external VXLAN device maps VLANs to VNIs. BGP EVPN has separate per-VNI import and export targets. A bridge can contain an Ethernet port and a VXLAN member. |

Classic IOS and controller-managed IOS XE do not inherit the autonomous IOS XE fabric commands. See the [per-profile inventory](../inventory/matrix.csv) for the specific gaps.

## Replaying a guest result

From the project root, use the saved candidate and the selected readback together.

```python
from pathlib import Path
from opennv_rosetta import check_device

base = Path("fixtures/captures/vyos/fabric")
check = check_device(
    "vyos",
    (base / "candidate.set").read_text(),
    readback=(base / "running-readback.set").read_text(),
)
assert check.comparison == "equivalent-model"
assert check.candidate.round_trip and not check.candidate.unresolved
assert "fabric-underlay-and-forwarding-review-required" in check.candidate.issues
```

Missing BGP neighbors in configuration fragments, missing VTEP sources and unresolved attachment references are reported by `check_references`. A profile mismatch or a conflicting EVPN replacement raises `ConfigError`. Device review is still required when the configuration round-trips.

## What the guests returned

- [cEOS trial one](../fixtures/captures/eos/fabric/trial-1.json) retained two mismatches. [Trial two](../fixtures/captures/eos/fabric/trial-2.json) used the same commands and matched all six cases. EOS combined VLAN declarations and used colon-separated MAC octets. The second flood-list check includes its source interface and VLAN binding. Each selected command must match its complete parent path.
- [VyOS](../fixtures/captures/vyos/fabric/provenance.json) committed and returned eleven lines including head-end replication, distinct import and export commands, bridge membership and a VLAN-to-VNI mapping. No configuration was saved across reboot.
- SONiC VS matched six [tunnel and mapping](../fixtures/captures/sonic/campaigns/sonic-fabric-6/manifest.json) inputs and three [global](../fixtures/captures/sonic/campaigns/sonic-fabric-globals-3/manifest.json) inputs. The older cases that omitted the required VLAN field remain available to reproduce the gap.

The lab entry points are `bash lab/eos/run.sh campaign-fabric-canonical`, `bash lab/vyos/run.sh fabric` and `bash lab/sonic/run.sh campaign lab/sonic/campaign-fabric-6.json`. Use an empty lab slot for each run. A separate directory for a fresh trial keeps existing evidence intact.
- [VyOS unicast VXLAN](../lab/vyos/vxlan/) separately exercised an addressed VTEP and an in-guest Linux peer on VNI 10120. The two endpoints exchanged six successful inner echo requests and replies. This static tunnel test does not exercise the EVPN configuration above.

## Before rollout

For each production release and SKU, check underlay routes and MTU, BGP family negotiation, route-target import and export isolation, learned remote MACs and ARP or ND, and bidirectional tagged traffic. Include unknown unicast and multicast replication, host moves, link loss, designated-forwarder transitions, duplicate address detection, restoration and rollback. Compare software and hardware forwarding state at the intended scale. A shared gateway MAC is one input to this assessment and does not establish active gateway behavior.
