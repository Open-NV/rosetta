# VyOS bond EVPN multihoming

Rosetta models EVPN multihoming on `bondN`. It retains an Ethernet segment identifier (ESI), the system MAC when applicable, optional designated forwarder (DF) preference and uplink tracking. Configure BGP EVPN and VXLAN separately.

A numeric local discriminator requires `es-sys-mac`. A full 10-byte ESI value is an alternative and cannot be combined with `es-sys-mac`. A DF preference requires a complete ESI. Uplink tracking may stand alone. These settings require `802.3ad` bond mode in this profile. The 10-byte ESI is normalized to lowercase hex on render. This multihoming profile excludes [zero ESI and MAX-ESI](https://www.rfc-editor.org/rfc/rfc7432.html#section-5). It also requires a nonzero unicast system MAC for numeric IDs.

```text
set interfaces bonding bond42 mode 802.3ad
set interfaces bonding bond42 member interface eth1
set interfaces bonding bond42 evpn es-id 42
set interfaces bonding bond42 evpn es-sys-mac 02:00:00:00:00:42
set interfaces bonding bond42 evpn es-df-pref 100
set interfaces bonding bond42 evpn uplink
```

The [VyOS 1.5.x bonding guide](https://docs.vyos.io/en/1.5/configuration/interfaces/bonding.html#evpn-multihoming) documents CE-to-multiple-PE EVPN multihoming, a shared ESI on the PE bonds, ESI forms, DF preference, and uplink tracking. It describes EVPN-MH as an alternative to MLAG. Traditional MLAG and MC-LAG peer links remain unverified.

The pinned command definition is [interfaces_bonding.xml.in at revision 879ddc3b32f6bc39e50c897b29afe77f919a80dd](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_bonding.xml.in). The pinned FRR renderer is [evpn.mh.frr.j2 at the same revision](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/data/templates/frr/evpn.mh.frr.j2). The XML definition includes the bond EVPN leaves and a ten-octet ESI form. It has a numeric range mismatch: `es-id` value help says 1–16,777,215, while its numeric validator says 1–65,535. This projection follows the stricter executable validator range of 1–65,535, pending clarification. The [pinned command-path index](https://github.com/vyos/vyos-1x/tree/879ddc3b32f6bc39e50c897b29afe77f919a80dd) recognizes all four selected command paths.

Manual review remains required for matching the ESI and system MAC across all attached PEs, peer BGP-EVPN and VXLAN configuration, route-target and VNI design, interface availability, and operational consequences of uplink-triggered protodown. The CLI definition proves a command path, not that a selected image or NIC can realize the overlay dataplane.

## Isolated readback

The [signed rolling ISO trial](../fixtures/captures/vyos/evpnbond/provenance.json) used 2026.12.24-0014 with one isolated bond member. The [five commands](../fixtures/captures/vyos/evpnbond/candidate.set) selected 802.3ad mode, eth1, numeric segment 42, its system MAC and DF preference 10. The [readback](../fixtures/captures/vyos/evpnbond/running-readback.set) quoted the final values and reproduced the same model. This trial leaves the ten-byte ESI, upper bounds, uplink tracking, remote PE, DF election and forwarding open. See the [lab procedure](../lab/vyos/evpnbond/README.md).
