# Check an assembled device configuration

Use `check-device` when the input should include all modeled local dependencies.
For isolated fragments use [audit](audit.md) to locate unsupported sections.
Use [audit-preview](../fixtures/manager/README.md) for a saved Catalyst SD-WAN
Manager response envelope. These commands neither connect to a device nor
modify one.

```sh
rosetta check-device iosxr fixtures/devices/fleet/iosxr.cfg
rosetta check-device eos planned.cfg --readback saved-running.cfg
rosetta check-device iosxe planned.cfg --implicit-vrf Mgmt-intf
```

Provide complete, same-profile native files with the same intended scope.
Only declare a VRF implicit after confirming it exists on the target. A missing
readback argument leaves the comparison unrequested. An empty file fails.
Readback collection, device identity, timestamps and change approval remain
the caller's responsibility.

The JSON report contains structural status, counts, problem codes and item
positions. It omits hostnames, commands, object names, configuration values
and file paths. **Use the top-level `passed_offline_checks` field for the
result.** The CLI exits 0 for a pass, 1 for failed checks and 2 for usage
or input file errors. Two identical files can fail the checks.

| Comparison | Meaning |
|---|---|
| `not-requested` | Only the candidate was supplied |
| `unavailable` | At least one input is empty, unsupported or failed its typed round trip |
| `different` | At least one modeled value differs |
| `identical` | Both native strings are exactly equal and represented by the model |
| `equivalent-model` | The strings differ and the typed models agree after canonicalization |

The comparison respects ordered policy lists. It can treat equivalent spellings,
formatting, order of system-ordered keyed lists and [known SONiC value types](sonic-readbacks.md)
as equivalent. An exact evidence requirement should demand `identical` as well
as a passing result.

## Find what changed

When the comparison is `different`, `changed_fields` names the settings that
differ in Rosetta’s model. If two ports have different descriptions, the
report lists `interfaces/interface/config/description` once. Port names,
descriptions and other values stay private. Check the two local files to
identify the affected ports and the direction of each change.

An added or removed entry names its list. A change inside an ordered policy
can name the whole list because changing order can change behavior. SONiC
also compares the canonical CONFIG_DB files. A difference visible only
in those files is labeled `CONFIG_DB`. An empty list can also mean that
comparison was unavailable or skipped. Always read `comparison`.

[Try two files from the virtual Arista switch](../lab/eos/vlan_restart/README.md#spot-the-unsaved-change-offline) to see how Rosetta caught unsaved changes to the native and allowed VLANs.

The [IOS XR example with an explicit MTU](../fixtures/devices/iosxr.cfg)
requires a hardware and encapsulation review. The example above uses a
[separate configuration](../fixtures/devices/fleet/iosxr.cfg) without that setting.

[Arista EOS can reorder secondary IPv4 addresses](../lab/eos/secondary/README.md). On EOS Ethernet interfaces with distinct, nonoverlapping IPv4 networks, the comparison ignores changes in secondary order. Changing the primary, an address or a prefix length still counts as a difference. Other platforms keep their original order checks.

## Checks performed

- Parse, validate, render and reparse each complete configuration. Compare both
  typed models and check [modeled local references](references.md).
- Reject partial [account metadata](local-access.md) in place of provisioned
  accounts. Credential-bearing commands stay outside the typed profile.
- Check VyOS input and rendered commands against the pinned path tree. Check
  SONiC CONFIG_DB table and field coverage on both sides of rendering.
  A missing schema path blocks this conservative check while its actual
  device applicability remains unresolved.
- Apply the [SONiC static OSPF checks](sonic-frr.md) when OSPF is present.
  Flag [unfiltered NAT bindings and unconfirmed administrative activation](nat44.md).
  These findings apply to the documented software profiles. They require
  review on other releases.

```python
from pathlib import Path
from opennv_rosetta import check_device

candidate = Path("fixtures/devices/fleet/iosxr.cfg").read_text()
result = check_device("iosxr", candidate)
assert result.passed_offline_checks
assert result.comparison == "not-requested"
```

The [combined fixtures](../fixtures/devices/) exercise all eight profiles.
The [tests](../tests/opennv/test_device_check.py) also remove an XR policy,
compare previously captured SONiC type differences and test identical files
that trigger known template hazards. Passing cannot establish feature parity,
permission to deploy, native command acceptance, operational state,
controller convergence, traffic behavior or rollback.

The checker requires separate [AAA access review](aaa-method-lists.md) for
explicit activation or method lists. The finding `aaa-access-review-required`
can coexist with an identical or equivalent readback. A configuration
comparison cannot show whether a management or recovery login will work.

## Hardware settings that still need review

Even an identical readback leaves the following operational checks open. Their findings keep `passed_offline_checks` false.

| Setting | What to verify |
|---|---|
| [Breakout](ethernet-breakout.md) | Port and optic capability, affected sibling ports and dependency migration. Managed XE also needs a Manager preview. |
| [PFC](pfc.md) | Peer support, priority-to-queue mapping and buffer capacity. Active NX-OS PFC and explicitly enabled link pause on one interface are rejected. |
| [TrustSec](trustsec-adapter.md) | Peer identity, tagging behavior, SGACL policy and monitoring state. |
| [SNMP notifications](snmp-notifications.md) | Supported event sources and a working notification receiver. |
| [SONiC chassis](sonic-chassis.md) | Sensor cadence, redundant power paths and system port mapping. Zero graceful shutdown timeout receives an additional immediate power-off finding. |

## SONiC configuration comparisons

Each input must independently parse, render and pass the round-trip check. The comparison then uses the rendered CONFIG_DB documents with sorted object keys. [RFC 8259 section 4](https://www.rfc-editor.org/rfc/rfc8259#section-4) defines object members as unordered. Arrays, CLI statement order, address-range endpoints, authentication method strings and explicit priorities retain their meaning. The original inspection snapshot remains available to the caller. Review flags, invalid inputs and unresolved references still affect the outcome.
