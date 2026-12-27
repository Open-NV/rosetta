# BFD configuration

`routing/bfd/setting` retains native scope and units. A timer changes the requested
interval. It does not establish a peer, activate a routing protocol or show a live
session. A protocol binding supplies no implicit timer values.

| Profile | Native scope | Limits in this model |
|---|---|---|
| IOS | Interface timers with `min_rx` | 50–999 ms, multiplier 3–50 |
| NX-OS | Interface timers with `min_rx` | 50–999 ms, multiplier 1–50. The default 50/50/3 settings can inherit global values on recent releases. |
| EOS | Interface timers with `min-rx` | 50–60000 ms, multiplier 3–50 |
| Autonomous IOS XE | OSPFv2 `bfd all-interfaces` | One matching process in the default VRF |
| IOS XR | Interface IETF mode and IPv4 or IPv6 fast detection | Explicit mode and address families. Use `parse_xr_session` for an example ending in `commit`. |
| VyOS | Named profiles and peer sessions | 10–60000 ms, multiplier 2–255. Peer options include source, VRF, profile, echo, passive, shutdown and multihop. |

On VyOS, multihop and IPv6 peers require explicit source addresses.
Link-local IPv6 peers also require a source interface. The
[VyOS commit validator](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/protocols_bfd.py#L36-L47)
enforces these constraints. Our [first IGP trial](../fixtures/captures/vyos/igp/)
failed at commit despite every path being valid. This implementation declines multihop with direct echo settings.
Use `check_references` to find missing profiles, source interfaces and VRFs.
A standalone fragment can refer to objects defined in other files. Verify
inherited settings on the chosen release before applying them.

SONiC static-route BFD flags remain part of [next-hop tracking](sonic-routes.md).
Managed IOS XE overlay BFD has different timers and ownership. The rows above
carry no claim about overlay sessions, BGP activation, authentication, negotiated
timers, failure detection, scale or hardware offload.

## References

Supported sources include the [Arista EOS BFD manual](https://www.arista.com/en/um-eos/eos-bidirectional-forwarding-detection), [Cisco IOS XE 17.x IP Routing Configuration Guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing.pdf), [Cisco IOS XR NCS 560 BFD guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs560/routing/70x/b-routing-cg-70x-ncs560/implementing_bfd.pdf), and [VyOS rolling BFD documentation](https://docs.vyos.io/en/rolling/configuration/protocols/bfd.html). Cisco NX-OS examples are documented in the [Nexus 9000 interfaces guide, release 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/interfaces/cisco-nexus-9000-series-nx-os-interfaces-configuration-guide-release-107x/m_configuring_bidirectional_forwarding_detection_93x.html). Classic IOS is grounded in the [IOS protocol-independent command reference](https://www.cisco.com/c/en/us/td/docs/ios/iproute_pi/command/reference/iri_book/iri_pi1.html).

After adding the IPv6 source address, [trial two](../fixtures/captures/vyos/igp/#second-trial)
confirmed storage of the named timers and IPv4 and IPv6 peer settings.
The isolated node had no BFD peer. The tests also change one stored receive
timer to ensure drift is detected.
