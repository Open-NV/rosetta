# SONiC

SONiC is an open network operating system built around a Redis-backed CONFIG_DB source of configuration consumed by services and translated toward platform/ASIC-specific behavior. The native fixture representation here is a JSON object that can be merged into a `config_db.json`; it is not a vendor-neutral CLI transcript. Exact schema and support vary with SONiC distribution, release, platform/HW-SKU, and the versions of sonic-buildimage, sonic-swss, FRR, and SAI.

## Lab and validation constraints

- The upstream virtual switch/VS environment is useful for schema, control-plane and basic forwarding exercises. It does not reproduce a production ASIC, transceiver inventory, lane map, buffer profile, platform plugins, or all hardware capabilities. Validate hardware-dependent behavior on the intended platform.
- CONFIG_DB rows can depend on existing `PORT` names and relationships. A fixture is a fragment: merge it with platform defaults and satisfy dependencies before applying it. The examples use Ethernet0/4 etc. illustratively; real port names, aliases and speeds come from the platform inventory. The ACL_TABLE/ACL_RULE fragments follow the upstream ACL design document but are not present in the current sonic-paths YANG path index, so those rows are explicitly marked for per-build verification.
- SONiC is a family of images and downstream distributions. Confirm the schema in the exact release and inspect generated/running state after applying. In particular BGP table shape, ACL match/action support, VRF, subinterfaces, VXLAN/EVPN, QoS, and MACsec are not uniform across builds and ASICs.
- Upstream MACsec design uses `MACSEC_PROFILE` and the `PORT.macsec` reference, with CAKs/CKNs and cipher policy. The daemon, SAI/ASIC, port capability, release integration and security policy must all support it. Fixture keys are synthetic lab values only.

## Native configuration examples

[Routing selected traffic to a next hop](../sonic-redirect.md) uses ingress ACLs. The examples include both address families, groups and port-only redirects. They show which fields the virtual switch saved.

[`fixtures/research/sonic.json`](../../fixtures/research/sonic.json) contains CONFIG_DB JSON fragments spanning port, VLAN, LAG, L3/loopback/subinterface, IPv4/IPv6 BGP, ACL, VRF, VXLAN/EVPN, mirroring, STP, DHCP relay, NTP, telemetry, QoS, breakout and MACsec. MACsec key fields are explicit placeholders; replace them only in a controlled lab. Each `native` value is a JSON object encoded as a string, as required by the research fixture format.

## Sources

- [Upstream SONiC architecture](https://github.com/sonic-net/SONiC/wiki/Architecture)
- [Upstream SONiC configuration schema documentation](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/doc/Configuration.md)
- [Upstream SONiC user manual](https://github.com/sonic-net/SONiC/blob/master/doc/user-manual/SONiC-User-Manual.md)
- [Upstream SONiC ACL design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md)
- [Upstream SONiC MACsec design](https://github.com/sonic-net/SONiC/blob/master/doc/macsec/MACsec_hld.md)
- [Upstream SONiC telemetry YANG model](https://github.com/sonic-net/sonic-buildimage/blob/master/src/sonic-yang-models/yang-models/sonic-telemetry.yang)
- [Upstream SONiC VXLAN/EVPN design](https://github.com/sonic-net/SONiC/blob/master/doc/vxlan/EVPN/EVPN_VXLAN_HLD.md)
