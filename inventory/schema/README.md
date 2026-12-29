# Release-specific model index

[Look up configuration paths by feature and platform](search.md). These are search hints only.

| Target | Source snapshot | Contributing files | Branches | Configuration paths | Schema diagnostics |
|---|---|---:|---:|---:|---|
| Classic IOS | [Cisco virtual feature lists](../README.md#platform-and-image-references) | — | — | — | No matching native model set selected |
| [iosxe](iosxe.csv) | [Upstream](https://github.com/YangModels/yang/tree/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/17151) | 193 | 584 | 156,882 | None reported |
| [iosxe_sdwan](iosxe_sdwan.csv) | [Upstream](https://github.com/YangModels/yang/tree/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xe/cedge/1721) | 111 | 349 | 96,258 | BAD_STATUS_REFERENCE × 1, LEAFREF_IDENTIFIER_NOT_FOUND × 699, PATTERN_ERROR × 1, XPATH_SYNTAX_ERROR × 3 |
| [nxos](nxos.csv) | [Upstream](https://github.com/YangModels/yang/tree/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/nx/10.4-4) | 1 | 184 | 10,121 | None reported |
| [iosxr](iosxr.csv) | [Upstream](https://github.com/YangModels/yang/tree/2827d0dae8946b7e3248cd4fc1db63e672229215/vendor/cisco/xr/2421) | 577 | 804 | 50,049 | MODULE_NOT_FOUND × 1 |
| [eos](eos.csv) | [Upstream](https://github.com/aristanetworks/yang/tree/86a18e7a72a3250c9052a4c7be641b27906e3a30/EOS-4.35.0F) | 1 | 114 | 1,257 | None reported |
| [sonic](sonic.csv) | [Upstream](https://github.com/sonic-net/sonic-buildimage/tree/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models) | 144 | 249 | 1,841 | MODULE_NOT_FOUND × 5 |
| [vyos](vyos.csv) | [Upstream](https://github.com/vyos/vyos-1x/tree/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions) | 123 | 159 | 8,944 | None reported |

The published index filters named non-Ethernet access technologies and obsolete aggregation modes before computing branch digests and building the VyOS path checker. Shared modules remain available for Ethernet references, logical interfaces, management and routing, including RIP. Unconstrained values, dynamic names and generic paths can still refer to other media. The diagnostics describe the original schema load.

The counts measure schema surface. They do not count independent features, supported SKUs or native forms that Rosetta can translate. File and branch pairs group paths by origin. The digest covers sorted path and type pairs within each group. Identical paths can appear under different origins or releases.

IOS XE 17.15.1, cEdge 17.2.1, IOS XR 24.2.1 and NX-OS 10.4(4) use selected Cisco native modules. The cEdge snapshot is historical and includes shared IOS XE modules. It cannot establish which commands Manager permits. The SONiC snapshot uses upstream static modules only. Generated templates, deviations, advertised capabilities, when conditions, licensing and dependencies still need per-image reconciliation. Unresolved references remain visible above. Never treat these indexes as validated schemas for a live device.

Arista EOS 4.35.0F includes read+write paths from its path report. That report is distinct from the 4.35.8M lab image. VyOS rolling uses XML leaf commands after resolving local includes. A {key} denotes a user-supplied name. Blank diagnostics on these two sources reflect extraction without pyang.

Run `python tools/schema_index.py --full` after installing the development extras to fetch the pinned sources and emit local per-path TSVs under `.lab-cache/sources/`. Review diffs before refreshing the checked-in summaries. The source checkouts and full vendor models stay outside the published distribution.
