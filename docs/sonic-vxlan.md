# SONiC VXLAN typed profile

`opennv_rosetta.sonic_vxlan` parses and renders the VXLAN-related portion of
SONiC CONFIG_DB without applying configuration to a device. The shared
candidate stores tunnels, VLAN-to-VNI maps, and the EVPN NVO under
`device.overlays.vxlan`. It uses `network-instances.network-instance.config.vni`
for VRF VNIs and the existing interface `vrf` field for a VLAN-to-VRF link.

The native table layouts follow the pinned `sonic-vxlan.yang` and `sonic-vrf.yang`
models. Upstream SONiC configuration documentation describes a maximum of two
VXLAN tunnel rows and the `VXLAN_TUNNEL_MAP` / `VXLAN_EVPN_NVO` table layout.
The parser requires tunnel source IPs, permits optional destination IP and
`uniform`/`pipe` TTL mode, enforces the two-tunnel and one-NVO YANG limits, and
checks that maps and NVOs reference configured tunnels. A VLAN map must refer
to a configured VLAN and each VLAN and VNI target may appear only once.

For a candidate with VXLAN objects, each nonzero `VRF.vni` must match
one VLAN-to-VNI row, and the associated `VLAN_INTERFACE.vrf_name` must point to
that same VRF. A VRF VNI also requires an EVPN NVO. This follows upstream SONiC
EVPN configuration guidance for the L3 VNI, VLAN and VRF relationship.

A standalone VRF fragment can be checked without the related overlay.
A VRF value of zero denotes no VNI mapping. Mapped VNIs use the 24-bit
range `1..16777215`. The pinned VXLAN
YANG model's VLAN pattern names the VLAN (`Vlan100`), while upstream
`Configuration.md` examples show the numeric ID (`100`) in the VXLAN map's
`vlan` value. The parser accepts both documented forms and preserves the input
form through the shared YANG model. Each map carries an integer VLAN ID.
The optional `vlan-encoding` leaf is `numeric-string` only for the numeric
spelling. An absent leaf renders `Vlan<number>`, as do `VLAN_INTERFACE`
and `VLAN` row keys. The device check flags numeric map values for release
review because the pinned YANG pattern expects the prefixed form.

`render(config)` returns a native table fragment. `render(config, db)` merges
the typed rows into an existing database object and keeps unrelated tables,
existing VLAN/VRF fields and rows, and unrelated rows in the VXLAN tables. The
shared SONiC renderer uses the same module and rejects VRF VNI input for other
platforms.
Neither method creates VLAN membership, interface addresses, underlay routing,
BGP peers, or BGP EVPN route-target configuration. Those prerequisites remain
outside this profile.

Validation covers JSON duplicate members, table and field shapes, native keys,
VTEP IP family consistency, duplicate VLAN/VNI targets, references, and VNI
bounds. It does not prove that a platform supports the selected tunnel mode,
that the underlay is reachable, or that BGP EVPN has exchanged routes.

## Image schema and storage comparison

On [VS master.1318746-cbd805516](../fixtures/captures/sonic/vxlan-schema/trial-1/provenance.json)
the packaged SonicYang library loaded, validated and returned the supplied
fields for 13 of 31 [fixed inputs](../lab/sonic/vxlan_cases.py). The other
18 failed during loading. [All outcomes](../fixtures/captures/sonic/vxlan-schema/trial-1/observations.json)
are recorded by ID. Two separate storage campaigns compared the supplied
CONFIG_DB fields. No rejected input was submitted to an operational switch.

| Input group | Packaged model | Separate CONFIG_DB comparison | Rosetta |
|---|---|---|---|
| Two historical maps missing the VLAN field and table | Rejected | Supplied fields matched in the earlier captures | Preserve as incomplete fragments |
| Two complete maps with `120` | Rejected | Both matched | Round-trip and flag for release review |
| Two complete maps with `Vlan120` | Accepted | Both matched | Round-trip |
| Dotted names and a digit-leading tunnel | Accepted | All four matched | Round-trip |
| Two other map labels | Accepted | Outside the storage runs | Round-trip |
| VLANs 2 and 4094, VNIs 1 and 16777215 | Accepted | All matched | Round-trip |
| Map without the VLAN table, with `Vlan120` supplied | Accepted | Outside the storage runs | Require matching VLAN context |
| Fourteen other malformed or incomplete controls | Rejected | Outside the storage runs | Reject |

The [VXLAN model](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vxlan.yang#L62-L117)
uses a prefixed VLAN string and comments out the VLAN leaf reference.
The [configuration examples](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/doc/Configuration.md#vxlan)
show decimal strings. Rosetta keeps the original spelling. For this image
use the prefixed form for candidate review. The map key is an independent
name. A name like `Vlan120` cannot supply a missing VLAN field. The
[VLAN model](https://github.com/sonic-net/sonic-buildimage/blob/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-yang-models/yang-models/sonic-vlan.yang#L239-L255)
also checks the VLAN key against its ID. The standalone parser and merge
helper reject contradictory IDs.

The [four companions](../fixtures/captures/sonic/campaigns/sonic-vxlan-companions-4/manifest.json)
and [eight boundary cases](../fixtures/captures/sonic/campaigns/sonic-vxlan-boundaries-8/manifest.json)
are independent observations. The latter preserve a digit-leading tunnel,
dotted tunnel, map and NVO names, plus numeric boundaries. This profile
limits each name to 64 ASCII characters, with a letter or digit first and
no empty dot-separated components. The local checks exclude embedded
CONFIG_DB separators. Confirm platform reservations and actual VLAN/VNI
programming before use. Neither experiment establishes reload persistence,
a remote VTEP session, hardware support or packet forwarding.

Replay with `python -m pytest -q tests/opennv/test_sonic_vxlan_recordings.py`.

## References

- [Pinned SONiC VXLAN YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vxlan.yang)
- [Pinned SONiC VRF YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-vrf.yang)
- [Upstream SONiC CONFIG_DB reference](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md#vxlan)
- [Upstream SONiC EVPN VXLAN design](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md)
- [Cisco DevNet SONiC EVPN/VXLAN example and prerequisites](https://developer.cisco.com/docs/sonic/vxlan-evpn/)
