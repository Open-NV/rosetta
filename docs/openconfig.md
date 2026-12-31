# Using OpenConfig JSON

[Start with the three README examples](../README.md#1-raw-configuration--openconfig-json). `parse --openconfig` reads device commands and writes OpenConfig JSON. `translate --openconfig` reads that JSON and writes commands for the selected target. Both work offline.

Omit the flag to use Rosetta’s broader model, whose top-level key is `opennv-rosetta:device`. Rosetta stops if it cannot represent the whole input. For example, translating a complete router configuration that includes RIP through this OpenConfig subset will fail. Use the broader model for RIP.

## Move a tagged Ethernet link from IOS XE to EOS

The IOS XE router calls this link `GigabitEthernet0/0/0.17`. Its local subinterface number is **17**, but the VLAN carried on the wire is **410**. Replacing the router with an EOS switch changes the port name. It should leave those two numbers, the IPv4 and IPv6 addresses, DNS and NTP unchanged.

| Stage | Device configuration | OpenConfig JSON |
|---|---|---|
| Before | [IOS XE](../examples/iosxe-extranet.cfg) | [IOS XE settings](../examples/iosxe-extranet.json) |
| After | [Arista EOS](../examples/eos-extranet.cfg) | [EOS settings](../examples/eos-extranet.json) |

Run from the repository root after installation. Use the parent port names without the subinterface suffix.

```sh
.venv/bin/rosetta parse iosxe examples/iosxe-extranet.cfg --openconfig > source.json
.venv/bin/rosetta validate source.json --openconfig
.venv/bin/rosetta translate eos source.json --openconfig --rename-interface GigabitEthernet0/0/0=Ethernet1 > target.cfg
.venv/bin/rosetta parse eos target.cfg --openconfig > target.json
diff -u examples/eos-extranet.cfg target.cfg
diff -u examples/eos-extranet.json target.json
```

Both comparisons should be silent. Comparing `source.json` with `target.json` instead shows the two places where OpenConfig stores the parent name. The VLAN appears under `openconfig-vlan:vlan → match → single-tagged → config → vlan-id`. The new EOS line is `encapsulation dot1q vlan 410`.

Repeat `--rename-interface SOURCE=TARGET` for additional ports. Each mapping moves the parent and its subinterfaces together. Descriptions stay unchanged. A missing source, duplicate mapping, conflicting destination or incompatible interface type stops translation. Rosetta cannot discover whether a port exists or is free on your hardware.

**SONiC and VyOS need a different port plan for this example.** Their supported Ethernet configurations use the VLAN as the subinterface number. Rosetta rejects the combination of unit 17 and VLAN 410 for these targets. It will carry unit 410 on VLAN 410.

For a dual-stack link on a VyOS router, [convert nested configuration to OpenConfig and EOS](vyos-tree.md#try-a-tagged-ethernet-link).

## Supported settings

| OpenConfig model | What Rosetta can translate |
|---|---|
| [System](../ntc_rosetta/yang/openconfig/release/models/system/openconfig-system.yang) | Hostname, domain name, ordered DNS search domains, DNS and NTP server IP addresses, explicit NTP enablement on supporting targets |
| [Interfaces](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-interfaces.yang) | Recognized Ethernet and loopback names, type, description and explicit administrative state. A tagged unit can have its own description and state. |
| [Interface IP](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ip.yang) | IPv4 and IPv6 addresses and prefix lengths. Addresses on the parent use unit 0. |
| [VLAN](../ntc_rosetta/yang/openconfig/release/models/vlan/openconfig-vlan.yang) | One exact 802.1Q tag on routed Ethernet. Standalone IOS XE and IOS XR also support an exact pair of 802.1Q tags in outer and inner order. |
| [Network instance](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance.yang) | Named Layer 3 VRFs and membership by port and unit. Include each referenced VRF declaration. |

Rosetta checks the [OpenConfig YANG library bundled by NTC](../ntc_rosetta/yang/openconfig.json). OpenNV enables the [network instance identities](../ntc_rosetta/yang/openconfig/release/models/network-instance/openconfig-network-instance-types.yang) so the validator recognizes `L3VRF`. Your device may support a different release or fewer settings.

- **Servers.** DNS uses port 53 and NTP uses 123. Input may omit these defaults. Export writes them explicitly. Nonstandard ports, NTP hostnames, authentication, peers and source overrides need the broader model or separate review.
- **Addresses.** Use one IPv4 address per unit, before IPv6 addresses. The mapping cannot identify a primary address among several IPv4 entries or preserve the order of interleaved address families.
- **Tags.** A nonzero unit needs one exact match. The mapping assumes the model’s default 802.1Q tag protocol. It rejects 802.1ad overrides, native VLANs, tag ranges, multiple matches and rewrite rules. An empty parent declaration alongside tagged units is ambiguous. An implied parent alone produces no extra device commands.
- **VRFs.** The member ID is the native interface name, such as `Ethernet1.410`. Its reference identifies parent `Ethernet1` and unit `410`. Each unit belongs to at most one VRF. Route targets, route distinguishers and routing policy fall outside this mapping.

## Python

Use the source platform when exporting and the destination platform when importing. This matters for SONiC, where the tag is part of the CONFIG_DB key, and IOS XR, which records its outer tag protocol.

```python
from pathlib import Path
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

source = Path("examples/iosxe-extranet.cfg").read_text()
data = to_openconfig(parse("iosxe", source), platform="iosxe")
ports = {"GigabitEthernet0/0/0": "Ethernet1"}
candidate = from_openconfig(data, platform="eos", interface_map=ports)
target = translate("eos", candidate)
assert target == Path("examples/eos-extranet.cfg").read_text()
```

## What the tests show

The [Ethernet tests](../tests/opennv/test_openconfig_wan.py) exercise all eight OS profiles offline. They also replay four [SONiC CONFIG_DB captures](../fixtures/captures/sonic/campaigns/sonic-wan-6/), the VRF declaration and tagged interface from [EOS](../fixtures/captures/eos/wan/trial-1.json), and the Ethernet lines from [VyOS](../fixtures/captures/vyos/wan/running-readback.set). The [system tests](../tests/opennv/test_openconfig_system.py) compare DNS and NTP commands across all eight profiles.

Matching configuration proves only that the tested settings survived conversion. Before deployment, check addresses, VRF membership, routing, reachability and rollback on the intended release and hardware. [Contribute a sanitized example](../CONTRIBUTING.md#share-a-production-example) if a production configuration behaves differently.
