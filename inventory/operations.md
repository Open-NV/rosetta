# Operational commands and Manager queries

These examples inspect running state, query controller inventory, send probes or initiate a capture. Rosetta treats them as data. The regression suite verifies that none is accepted as persistent configuration. CI and lab runners do not execute these examples. Manager GET examples contain only a path and a synthetic identifier where required.

Review the linked platform, release and prerequisites for each example. Limit live captures to approved isolated interfaces and sanitize all results. Even read-only output can expose addresses, license data or packet contents.

The [gap report](gaps.csv) lists these IDs separately from configuration examples. [Controller preview fixtures](../fixtures/manager/README.md) cover the saved Manager API responses. Neither collection proves a device change or a successful software upgrade.

## [eos](../fixtures/operations/eos.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show boot-config` | EOS 4.36+ operational inspection of boot settings. Output can disclose image names and system details, so sanitize before sharing. This does not install or select an image. [Reference](https://www.arista.com/en/um-eos/eos-switch-booting-commands) |
| EOS extensions | `show extensions` | Read-only inventory of extensions available/installed on EOS 4.35.1+. Extension package names can disclose installed software. Use on supported hardware/image only. [Reference](https://www.arista.com/en/um-eos/eos-managing-eos-extensions) |
| Failure and upgrade behavior | `show reload cause` | Read-only inspection of the most recent reset/reload cause on EOS. Availability and detail depend on platform and release. Review output for identifiers before exporting. [Reference](https://www.arista.com/en/um-eos/eos-system-reset) |
| Licensing | `show license` | CloudEOS/vEOS Router license inspection only. This product-specific command is not evidence that every EOS switch platform uses this licensing model. Output can reveal serial/MAC/license information. [Reference](https://www.arista.com/en/cg-veos-router/veos-router-license-management) |
| Packet capture | `tcpdump interface Ethernet1 packet-count 10` | Bounded read operation syntax for EOS native tcpdump. Captures can contain sensitive payloads and reveal addresses. This example is not to be executed or saved without explicit scope and authorization. Ethernet1 and packet-count support vary by platform. [Reference](https://www.arista.com/assets/data/docs/Manuals/EOS-4.20.1F-Manual.pdf#page=191) |
| Zero-touch provisioning | `show zerotouch` | Arista ANTA uses this operational command to inspect zero-touch state on EOS. This fixture does not initiate provisioning, serve a boot file or change startup settings. [Reference](https://anta.arista.com/v0.5.0/api/tests.configuration/) |

## [ios](../fixtures/operations/ios.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Licensing | `show license status` | Classic Cisco IOS software activation command reference. Privileged EXEC readback of entitlement and license state only. Release and platform support vary. Output can expose device identity and entitlement metadata, so keep collected output private. This does not activate, reserve, or change a license. [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/csa/command/csa-cr-book/csa-s1.html) |
| Packet capture | `show monitor capture point all` | Cisco IOS EPC command reference. Use where EPC is supported (command history begins at IOS 12.4(20)T, with platform-specific integrations). Read-only inspection of existing capture configuration and state. Does not start or clear a capture. Output can contain packet-derived data. [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/command/epc-cr-book/epc-cr-m1.html) |

## [iosxe](../fixtures/operations/iosxe.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Failure and upgrade behavior | `show archive` | IOS XE configuration archive and rollback guide. Read-only inspection of configured archive history and available archived configurations. Result depends on archive configuration and retained files. This command does not initiate rollback or alter running configuration. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/system-management/system-management/m_cm-config-rollback-0.html) |
| Licensing | `show license status` | IOS XE Smart Licensing Using Policy command reference, Cisco IOS XE Amsterdam 17.3.2 guidance. Privileged EXEC status read only. Availability and displayed fields depend on release and licensing mode. It neither authorizes nor modifies an entitlement. Treat device and account metadata in output as private. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sl_using_policy/b-sl-using-policy/cmd_ref.html) |
| Packet capture | `show monitor capture LAB parameter` | Autonomous IOS XE Embedded Packet Capture guide. Inspect an already-defined capture only. This show command does not start, stop, export, or clear capture data. EPC support and capture-point details vary by platform and release. Existing output can expose packet-derived information. [Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/epc/configuration/xe-17/epc-xe-17-book/nm-packet-capture-xe.html) |

## [iosxe_sdwan](../fixtures/operations/iosxe_sdwan.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show sdwan software` | Cisco IOS XE Catalyst SD-WAN 17.2.1r and later install/upgrade guide. Privileged EXEC readback of active and previous software versions on cEdge. It does not install, activate, or set a default image. Version output is device-specific. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/sdwan-xe-gs-book/install-upgrade-17-2-later.html) |
| Chassis and stacking | `show inventory` | Managed cEdge privileged EXEC. Review the installed chassis and module product IDs against the supported bill of materials for the exact release. This does not establish stacking, redundancy or hot-swap support. Exclude serial numbers from public evidence. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) |
| Controller connections | `show sdwan control connections` | Cisco IOS XE Catalyst SD-WAN Qualified Command Reference. Privileged EXEC on a controller-managed cEdge, command introduced in 17.2.1v. Reports active overlay/control-plane connections only. It does not reset sessions. Output may contain system and peer addresses. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) |
| Environmental alarms | `show environment all` | Read-only operational check documented for Catalyst 8500 Edge hardware. Sensor and alarm coverage is SKU-specific. Do not infer equivalent coverage on virtual cEdge or other chassis. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8500/hardware-installation-guide/b_C8500_HIG/m_Prep_Site.html) |
| Environmental alarms | `show facility-alarm status` | Read-only operational check documented for Catalyst 8500 Edge hardware. Verify the command and alarm inventory on the exact physical platform and software release. No alarm remediation or acknowledgement is requested. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/cloud_edge/c8500/hardware-installation-guide/b_C8500_HIG/m_Prep_Site.html) |
| OMP | `show sdwan omp peers` | Qualified command reference for cEdge and SD-WAN controllers; `show sdwan omp peers` was introduced in 16.12.1. Privileged EXEC readout of OMP peers and route counts. It does not reset peering. Do not apply to vEdge CLI syntax. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) |
| Optics and PHY | `show interfaces GigabitEthernet0/0/0 transceiver` | The qualified show interfaces reference lists the transceiver option. Check its output on a physical port with a compatible optical module. Confirm the interface name and DOM support on the selected cEdge. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=1141) |
| Overlay BFD | `show sdwan bfd summary` | Cisco Catalyst SD-WAN Monitor and Maintain guide documents cEdge `show sdwan bfd summary`. Read-only aggregate overlay BFD session state. Requires an operational SD-WAN overlay for meaningful counts. It does not clear counters or alter sessions. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/Monitor-And-Maintain/monitor-maintain-book.pdf#page=159) |
| Packet capture | `show monitor capture` | Cisco IOS XE Catalyst SD-WAN Qualified Command Reference. Use on cEdge releases supporting the `show monitor capture` command. Inspect capture state/details only. It neither creates nor starts the capture. Captured packet metadata may be sensitive. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide.pdf#page=1066) |
| Vendor APIs | `GET /dataservice/device` | Manager 26.2 inventory query after session setup. The example omits host, session headers and cookies. Check authorization and inventory response fields on the installed release. [Reference](https://developer.cisco.com/docs/sdwan/getting-started/) |
| Vendor APIs | `GET /dataservice/device/interface?deviceId=192.0.2.10` | Manager 26.1 interface status query using a synthetic device ID. This reads operational state. Streaming telemetry, gNMI, and subscription setup still require separate tests. [Reference](https://developer.cisco.com/docs/sdwan/get-device-interface/) |
| Zero-touch provisioning | `show sdwan certificate validity` | Managed cEdge privileged EXEC. Check validity of the certificate used in PnP or bootstrap onboarding. Verify the clock and controller authorization independently. Keep device identity and certificate output private. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) |
| Zero-touch provisioning | `show sdwan control local-properties` | Managed cEdge privileged EXEC. Compare local identity to the authorized WAN edge and expected fabric before checking control connections. No enrollment, claim or template attachment is implied. Keep serial numbers and addresses private. [Reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-troubleshooting-commands.html) |

## [iosxr](../fixtures/operations/iosxr.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show install request brief` | Cisco 8000 IOS XR software package command reference; `show install request brief` is available from IOS XR 7.0.12. XR EXEC read-only status for active/incomplete install requests. It does not start, abort, or complete an install. [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-software-package-mgmt-commands.html) |
| Licensing | `show license summary` | IOS XR Smart Licensing command reference; `show license summary` is XR EXEC read-only and was introduced in 6.1.1. Availability and columns vary by platform and licensing mode. It only displays status/usage and cannot activate or reserve entitlements. [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/licensing/cmd/ios-xr-licensing-command-reference.pdf#page=36) |
| Zero-touch provisioning | `show ztp information` | Cisco NCS 540 IOS XR 26.1 and later ZTP-over-LAG guidance. XR EXEC status inspection only. Command does not initiate, clean, or restart ZTP. Detailed LAG fetcher state is platform-specific and requires the documented NCS540L environment. [Reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5xx/system-setup/26xx/b-system-setup-cg-26xx-ncs540/ztp-over-lag.html) |

## [nxos](../fixtures/operations/nxos.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show install all status` | Nexus 9000 NX-OS 10.7 upgrade troubleshooting guide. Read-only view of current or last install-all status and stage details. It does not launch or resume an upgrade. Output depends on whether a prior install operation exists. [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/troubleshooting/cisco-n9000-series-nx-os-troubleshooting-guide-release-10-7-x/software-upgrade-and-reboot-recovery/verification-commands-for-software-upgrades.html) |
| Boot and upgrade | `show install all impact nxos bootflash:nxos64.10.2.1.bin` | Nexus 9000 NX-OS 10.2 show-command reference. Non-executing compatibility and impact check for a candidate image already staged at the given local URI. The literal lab URI must be replaced with a valid staged image before use. The command does not install or reboot. [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/102x/command-reference/show/b_n9k_show_commands_1021/m_i_showcmds.html) |
| Packet capture | `ethanalyzer local interface mgmt limit-captured-frames 5` | Nexus 9000 NX-OS 10.7 Ethanalyzer guide. Bounded supervisor capture on the management interface, limited to five frames and without writing a capture file. This is a transient operational capture and does not capture hardware-forwarded data traffic. Use only where management-plane packet inspection is authorized. [Reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/troubleshooting/cisco-n9000-series-nx-os-troubleshooting-guide-release-10-7-x/troubleshooting-tools-and-methodology/ethanalyzer.html) |

## [sonic](../fixtures/operations/sonic.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show boot` | Current upstream CLI maps show boot to sonic-installer list. It reports installed/default image state without installing or rebooting. Output may include version/platform details. [Reference](https://github.com/sonic-net/sonic-utilities/blob/master/show/main.py) |
| Clock | `show clock` | Current upstream sonic-utilities CLI implements show clock by displaying system date/time. Read-only. Timezone and clock source are platform/config dependent. [Reference](https://github.com/sonic-net/sonic-utilities/blob/master/show/main.py) |
| Failure and upgrade behavior | `show reboot-cause` | Read-only last reboot cause. Command/data availability depends on SONiC release and platform integration. History may expose usernames or comments. [Reference](https://github.com/sonic-net/SONiC/blob/master/doc/system-telemetry/reboot-cause.md) |
| ICMP and path discovery | `ping -c 3 192.0.2.1` | Uses the standard SONiC/Linux ping utility and an RFC 5737 documentation address. This sends three ICMP probes and is only a documented syntax example. Do not execute as part of fixture validation. [Reference](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/sonic_stretch_management_vrf_design.md) |
| ICMP and path discovery | `traceroute -m 5 192.0.2.1` | Uses the standard SONiC/Linux traceroute utility and an RFC 5737 documentation address. The command sends probes. Do not execute as part of fixture validation. Exact options vary with installed traceroute implementation. [Reference](https://github.com/sonic-net/SONiC/blob/master/doc/mgmt/sonic_stretch_management_vrf_design.md) |

## [vyos](../fixtures/operations/vyos.json)

| Feature | Command or request | Scope and source |
|---|---|---|
| Boot and upgrade | `show system image` | Read-only listing of installed images and running/default status on image-based VyOS. Image labels and storage details vary by release and installation. Sanitize output before sharing. [Reference](https://docs.vyos.io/en/rolling/installation/image.html) |
| Failure and upgrade behavior | `show version` | Read-only current system/build information for VyOS. Version and boot-source fields vary by release. Output can identify the installed image. [Reference](https://docs.vyos.io/en/rolling/operation/information.html) |
| Failure and upgrade behavior | `show log` | Read-only inspection of VyOS system messages. Logs may contain sensitive details. Limit and sanitize output before sharing. [Reference](https://docs.vyos.io/en/rolling/configuration/system/syslog.html) |
| Packet capture | `monitor traffic interface eth0` | Operational tcpdump-based live capture on an explicitly named interface. This can expose packet contents and runs continuously until interrupted with Ctrl-C. Never execute from fixture validation and only use with authorization. [Reference](https://docs.vyos.io/en/rolling/troubleshooting/monitoring.html) |
