# NX-OS Fabric Extender evidence and qualification

## Scope

The hardware fixtures exercise parent-switch FEX declarations and fabric uplink settings. They do not configure host-facing FEX ports, member channel groups, LACP, vPC, FEX descriptions or hardware type, serial constraints, queues, VLANs, or cabling. The typed projection represents the FEX feature activation, FEX ID, optional static pinning `max-links`, and a fabric uplink association. The generic `switchport` statement remains with the existing interface model.

The Cisco Nexus 9000 Release 10.5(x) guide documents installing and enabling the FEX feature set, FEX IDs 101 through 199, and attaching a FEX to a port channel with `switchport mode fex-fabric` and `fex associate`. It says the association command is entered under the port-channel interface. It also documents verification with `show fex` and `show interface port-channel ... fex-intf`. See the [Nexus 9000 FEX configuration guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fex/cisco-nexus-2000-series-nx-os-fabric-extender-configuration-guide-for-cisco-nexus-9000-series-switches--release-105x/m-configuring-fex.html).

The guide's dual-homed examples show physical Ethernet fabric members with FEX association and fabric mode as part of a port-channel or vPC topology. They do not establish that a standalone Ethernet uplink is valid for every Nexus 9000 and release. The fixture `nxos-n9k-fex-ethernet-fabric-uplink` therefore requires a specific platform and topology qualification before it can be treated as generally supported.

The Nexus 6000 Release 6.x documentation describes connections using multiple separate Ethernet interfaces or one port channel. Its FEX feature activation command is `feature fex`. The [Nexus 6000 FEX configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/layer2/6x/b_6k_Layer2_Config_6x/b_6k_Layer2_Config_602N12_chapter_01110.html) documents Ethernet and port-channel association. This differs from the Release 10.5 Nexus 9000 feature-set activation sequence.

The Nexus 6000 command reference documents `pinning max-links` for statically pinned uplinks with a range of 1 through 8 and default 1. It says the command applies when one or more statically pinned fabric interfaces connect the extender, and changing the count disrupts all FEX host interfaces while pinning is reassigned. See the [Nexus 6000 FEX command reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/command/reference/fex/7x/n6k-fex-cr/n6k-fex_cmds_p.html).

## Fixture evidence review

| Fixture | Evidence and qualification boundary |
| --- | --- |
| `nxos-n9k-hardware-fex-uplink` | The association uses the 10.5(x) port-channel procedure. This earlier example also includes `pinning max-links 1`. Rosetta preserves it on readback and flags the combination for review. Static pinning is a separate topology. Do not treat this row as a recommended port-channel configuration. |
| `nxos-fex-static-pinning-4` | The four independent Ethernet links and `max-links 4` are in scope for Nexus 6000 static pinning. The row now uses the Nexus 6000 `feature fex` activation command and cites the matching Nexus 6000 command reference. |
| `nxos-fex-static-pinning-8` | The row uses the Nexus 6000 `feature fex` activation command. The documented numeric range includes 8, but the exact parent, FEX, and eight usable fabric ports must support this arrangement. |
| `nxos-n6k-fex-ethernet-fabric-uplink` | The row now cites the Nexus 6000 Release 6.x guide, which documents direct association to an Ethernet interface. Confirm exact parent and FEX support before qualification. |
| `nxos-n9k-fex-multiple-port-channel-associations` | The command forms are documented, but each FEX attachment must be physically supported and independently mapped. This fixture does not prove that arbitrary multiple FEXs or port channels are supported on every N9K SKU. |
| `nxos-n9k-fex-port-channel-fex-id-199` | The FEX ID upper bound 199 is documented for the cited N9K guide. Port-Channel199 is only a synthetic identifier and needs a free, supported interface in a lab. |

The Nexus 6000 6.x configuration guide describes FEX IDs from 100 through 199 in that release family. The current model's 101 through 199 bound matches the cited Nexus 9000 Release 10.5 guide and all current fixtures. Do not generalize that bound to every NX-OS family or release.

## Physical qualification plan

1. Select and record an exact parent PID, NX-OS image and release, FEX PID, topology, and supported port and optic combination. Check the product compatibility and release documentation for that exact combination.
2. Capture the clean baseline using `show version`, `show inventory`, `show feature`, `show fex`, and running configuration for the intended uplinks. Confirm FEX IDs and channel numbers are unused.
3. Verify the release-specific FEX activation procedure. Use the N9K feature-set sequence only on a release that documents it. Use the N6K `feature fex` procedure for the documented Nexus 6000 release family.
4. Start with one documented port-channel uplink. Apply the FEX association and fabric mode only to the parent port channel. For a direct Ethernet association, use only a platform and topology for which Cisco documents that exact form.
5. Check the resulting configuration and status with `show fex`, `show fex <id> detail`, and the platform-supported `show interface ... fex-intf` commands. Confirm the expected FEX model, online state, fabric ports, and host-port pinning.
6. Qualify static pinning separately from port-channel operation. Use only supported standalone fabric links, set `pinning max-links` to the intended count, and verify the host-port distribution. Treat a max-links change as disruptive and verify host connectivity during planned link failure and recovery tests.
7. For a dual-homed or vPC deployment, qualify both peer switches together. Verify matching peer configuration and vPC consistency before testing FEX discovery, failover, and host connectivity.
8. Save before and after configuration and command output with the device model, software release, topology, and test outcome. Do not promote synthetic fixture assumptions to general platform support based on parser round trips alone.

## Limitations

The fixtures and parser tests validate command projection and model boundaries. They do not establish hardware compatibility, feature licensing, successful FEX discovery, fabric-link count, vPC correctness, traffic behavior, link-failure recovery, or support on unlisted releases. Cisco documents topology-specific feature support. For example, its Release 10.5(x) guide lists specific Nexus 9300 families and releases for dual-homed FEX. Use the compatibility documentation for the selected hardware and software rather than inferring support from the general command syntax.
