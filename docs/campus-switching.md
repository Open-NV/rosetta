# Campus VLAN and spanning-tree settings

Use the [research map](../inventory/research-map.psv) to locate the native examples for IOS, autonomous IOS XE and NX-OS. These are synthetic inputs for offline review. An image, VTP database and physical switch have yet to be tested together.

| Setting | Scope | What to check on the target |
|---|---|---|
| VTP | IOS and autonomous XE transparent mode, domain and versions 1–3. XE also accepts an explicit off setting. Nexus uses feature activation and versions 1 or 2. | Verify support on the actual release, current revision, domain and propagation before changing a VLAN database. Server, client, pruning, password and database migration remain open. |
| DTP | IOS and autonomous XE dynamic auto or desirable and explicit negotiation suppression on a fixed access or trunk Ethernet port | Confirm mode, tagging and allowed VLANs on both ends. Static Nexus ports carry no DTP state in this model. |
| MST | Region name and optional revision, disjoint instance VLAN lists and explicit bridge priorities | Check supported instance counts, active mode, revision, VLAN map, region digest and root selection across the domain. The model permits a stored region without enabling MST. |

The Nexus examples use Cisco's [documented VTP commands](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-107x/m-configuring-vtp.html). The original `nxos-vtp-transparent-domain` case includes a literal mode command. Cisco describes transparent as the default. Acceptance of that extra spelling remains an assumption for this fixture. Test it on the target release before use.

Cisco documents [IOS VLAN and port options](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst2960x/software/15-2_2_e/consolidated_guide/command_reference/b_consolidated_2960x_1522e_cr/b_consolidated_152ex_2960-X_cr_chapter_01.html), [IOS XE VTP](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-vtp.html), [XE VLAN trunks](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/lyr2-fwd/vlan/vlan-configuration-guide/configure-vlan-trunks.html) and [Nexus MST](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/layer-2-switching/cisco-nexus-9000-series-nx-os-layer-2-switching-configuration-guide-106x/m-configuring-mst.pdf). Confirm the platform-specific limit for each option.
