# Using OpenConfig JSON

The [README examples](../README.md#1-raw-configuration--openconfig-json) use the same setting in both directions. `parse --openconfig` reads device commands and writes OpenConfig JSON. `translate --openconfig` reads that JSON and writes commands for the selected target. Neither command connects to a device.

Omit the flag to work with the native Rosetta model, whose top-level key is `opennv-rosetta:device`. This model covers more features than the OpenConfig mapping. Rosetta rejects input that it cannot represent in full. It never exports the supported lines while silently discarding the rest of a configuration.

## Scope

| OpenConfig model | Mapped configuration |
|---|---|
| [System](../ntc_rosetta/yang/openconfig/release/models/system/openconfig-system.yang) | Hostname and domain name |
| [Interfaces](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-interfaces.yang) | Recognized loopback and Ethernet names, type, description and explicit administrative state |
| [Interface IP](../ntc_rosetta/yang/openconfig/release/models/interfaces/openconfig-if-ip.yang) | IPv4 and IPv6 addresses and prefix lengths on subinterface 0 |

Rosetta uses the [OpenConfig library bundled by NTC](../ntc_rosetta/yang/openconfig.json) for configuration validation. A device may implement a different revision or a smaller subset. Check your target’s capabilities before using any output.

Rosetta preserves the interface name. It derives the IANA type from the name and checks that the type is consistent on import. The list key and the matching configuration value must agree. On an untagged interface, an address is represented under subinterface 0. The mapping rejects multiple IPv4 addresses because it cannot reliably recover which address is primary from the OpenConfig list. Tagged interfaces, operational state, vendor extensions and unrelated features require another workflow.

## Validate or compare files

Run these commands after the [translation example](../README.md#3-cisco-ios-xe--openconfig-json--cisco-ios-xr).

```sh
.venv/bin/rosetta validate loopback.json --openconfig
.venv/bin/rosetta parse iosxr iosxr.cfg --openconfig > iosxr.json
diff -u loopback.json iosxr.json
```

Validation checks the bundled schema and the reversible mapping. A matching comparison verifies the settings represented in the two files. It says nothing about hardware availability, operational state or traffic.

## Python

```python
from pathlib import Path
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

source = Path("examples/iosxe-loopback.cfg").read_text()
data = to_openconfig(parse("iosxe", source))
target = translate("iosxr", from_openconfig(data))
assert to_openconfig(parse("iosxr", target)) == data
```

For additional mappings, contribute a minimal configuration, the intended OpenConfig JSON and an input that must be rejected. See the [contribution guide](../CONTRIBUTING.md#share-a-production-example).
