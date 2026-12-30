# Boot and provisioning settings

These examples let an operator compare offline declarations with expected configuration. Rosetta does not check files on a device, read certificates, install images, change a console rate, contact a bootstrap server or reboot equipment. A successful parse still produces a review finding in `check-device`. Review the exact hardware, installed release, boot loader, local image integrity, redundancy state and out-of-band recovery procedure before planning any change.

See [IOS XR firmware and chassis settings](xr-hardware.md) for automatic component upgrades, the power module policy and line card restarts.

On a Cisco 8000 running IOS XR, [`show install request`](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-software-package-mgmt-commands.html) reports the install transaction. Verify the active release and packages separately before and after testing rollback in a lab.

## Local images

| Profile | Preserved setting | Review separately |
|---|---|---|
| [IOS](../fixtures/research/ios.json) | [Cisco 1900](https://www.cisco.com/c/en/us/td/docs/routers/access/1900/software/configuration/guide/Software_Configuration/upgrade.html) local `flash0:` binary paths in declaration order | Configuration register, boot priority and fallback behavior |
| [Autonomous IOS XE](../fixtures/research/iosxe.json) | [ASR 900 install mode](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ha/configuration/xe-3s/asr903/17-1-1/b-ha-xe-17-1-asr900/m_installing_upgrading_software.html) package manifest or [C8000V bundle](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/access-and-use-the-grub-mode/accessing-and-using-the-grub-mode.html) binary on `bootflash:` | Install and bundle layouts, release, package consistency, filesystem and startup configuration |
| [NX-OS](../fixtures/research/nxos.json) | [Nexus 9000 10.6](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/command-reference/config/b_n9k_config_commands_1063/m_b_cmds.html) `boot nxos` with local binary and an omitted, single or dual supervisor selector | Actual supervisor count, compatibility and contents on each module |
| [EOS](../fixtures/research/eos.json) | [Aboot CLI](https://www.arista.com/en/um-eos/eos-switch-booting-commands) local `.swi` selector on `flash:`, `usb1:` or `file:` and explicit console speed | The selected file must remain available through reboot. Verify console access at the selected rate |

`cisco-boot/boot-entry` uses consecutive order values. Reordering fallback paths changes intent. A Nexus declaration without a supervisor retains the value `unspecified`. The explicit dual target retains `both`. Neither can be combined with another selector for the same device in this subset. A separate entry per supervisor is allowed. The [regression cases](../tests/opennv/test_cisco_boot.py) reject duplicate paths in one fallback list, overlapping supervisors and path traversal.

EOS keeps the [boot-config file](https://www.arista.com/en/um-eos/eos-configuration-files) separate from the CLI. The two helpers below only transform strings. They accept the local image selector and documented baud rates. The file renderer normalizes the leading slash on device paths. Supplying other keys, including network bootstrap or password settings, fails validation.

```python
from opennv_rosetta.eos_boot import parse_boot_config, render_boot_config

settings = parse_boot_config("SWI=flash:/LAB-EOS.swi\nCONSOLESPEED=19200\n")
assert settings["console-speed"] == 19200
assert render_boot_config(settings) == "SWI=flash:/LAB-EOS.swi\nCONSOLESPEED=19200\n"
```

## Cisco 8000 Bootz

The [Cisco IOS XR command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-management/b-system-management/m-ztp-commands.html) documents stored Bootz server information from 24.3.1 and VRF selection from 24.4.1. [Examples](../fixtures/research/iosxr.json) cover IPv4, IPv6, a DNS name, a management Ethernet VRF and a combined candidate. The model requires an explicit port and a simple local certificate reference under `/misc/disk1/`. It accepts the documented nested server readback with `action none` and renders the equivalent server declaration. No other action is modeled.

Run `check-device` to check the presence of the named management VRF and interface, then check their binding. It cannot establish DNS, routes, server identity, certificate validity or provisioning behavior. A Bootz client does not establish that the router exposes a RESTCONF server. [XR ZTP host files](iosxr-host.md) have a separate input format.

## Qualification boundaries

These examples use vendor documentation and synthetic filenames. No live boot, installation, failover or recovery test is claimed. Keep [operational checks](../inventory/operations.md) and [configuration cases](../inventory/matrix.csv) separate. Device-specific license imports, executable provisioning scripts, ROM monitor edits, software activation and supervisor switchovers are outside these parsers.
