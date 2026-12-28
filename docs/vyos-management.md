# VyOS management routing and discovery

The [management fixture](../lab/vyos/mgmt/candidate.set) puts an isolated
dual-stack Ethernet interface in a management VRF. Both static routes
belong to that VRF. The SSH listener uses the same routing context and one
of its addresses. The candidate disables forwarding for both families and
sets the advertised default-router lifetime to zero. It retains a separate
advertised IPv6 prefix with finite preferred and valid lifetimes.

| Area | Supported subset and constraints |
|---|---|
| [VRFs](https://docs.vyos.io/en/rolling/configuration/vrf/index.html) and [static routes](https://docs.vyos.io/en/rolling/configuration/protocols/static.html) | Named VRF, table, Ethernet membership, IPv4 and IPv6 route destinations with same-family next hops. Route scope survives translation. |
| [SSH](https://docs.vyos.io/en/rolling/configuration/service/ssh.html) | Explicit VRF, listen addresses and password-authentication disablement. Device checks flag missing VRFs and listener addresses absent from the selected VRF. Review alternative access before disabling authentication methods. |
| [Ethernet](https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html) | IPv6 duplicate address detection and autoconfiguration settings. |
| [Router advertisements](https://docs.vyos.io/en/rolling/configuration/service/router-advert.html) | Ethernet interface, minimum and maximum intervals, default-router lifetime and prefix lifetimes. A nonzero router lifetime must cover the maximum interval. Explicit preferred lifetimes cannot exceed the valid lifetime. |
| [IPv4](https://docs.vyos.io/en/rolling/configuration/system/ip.html) and [IPv6](https://docs.vyos.io/en/rolling/configuration/system/ipv6.html) | Each explicit disable-forwarding command sets its own VyOS forwarding-disabled leaf to true. Omission leaves the switch unspecified. Global routing commands on other profiles cannot be translated implicitly into a VyOS forwarding change. |

Two signed-image trials replayed the same 17 settings. [The first](../fixtures/captures/vyos/mgmt/provenance.json) checked commit and readback. [The second](../fixtures/captures/vyos/mgmt/trial-2/provenance.json) confirmed exact next hops in table 1001, absence of the same prefixes in the main table, both global forwarding switches disabled and one IPv4 listener on the configured SSH address and port. These checks did not exercise SSH access, gateway reachability, duplicate detection, router advertisements or forwarding. The rolling manual may change. Use the [pinned path catalog](vyos-paths.md) and the exact image identity in the capture when reproducing this result.
