# Check an assembled device configuration

Use `check-device` when the input should include all modeled local dependencies.
For isolated fragments use [audit](audit.md) to locate unsupported sections.
Use [audit-preview](../fixtures/manager/README.md) for a saved Catalyst SD-WAN
Manager response envelope. These commands neither connect to a device nor
modify one.

```sh
rosetta check-device iosxr fixtures/devices/iosxr.cfg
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

candidate = Path("fixtures/devices/iosxr.cfg").read_text()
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
