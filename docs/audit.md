# Native configuration audit

`opennv_rosetta.audit.audit(platform, text)` performs a read-only strict round-trip check of the whole native input and of independent source units. It reuses `inspect`, `parse`, and `translate`. It does not modify, apply, or execute configuration.

```python
from dataclasses import asdict

from opennv_rosetta.audit import audit

result = audit("ios", "hostname lab-edge\ninterface Ethernet1\n description uplink\n")
report = asdict(result)
print(report["accepted"], report["accepted_stanzas"], report["stanza_count"])
```

The frozen `AuditResult` and `StanzaAudit` dataclasses are directly usable with `dataclasses.asdict`. Their fields contain the platform name, booleans, counts, source bounds, units, and status strings only. They never retain or return native commands, table keys, addresses, descriptions, passwords, or other parameter values. Failure messages are not returned.

## Command line

Run `rosetta audit ios lab.cfg` for the same JSON report. Exit status 0 means the nonempty file and every independent unit passed and the applicable template checks found no issue. Exit status 1 indicates a coverage gap. Exit status 2 covers argument and read errors. The command never applies configuration.

## What to do if the file is unsupported

Find the first `unsupported` or `invalid` entry in `stanzas`. Use its `start` and `end` numbers to find the affected lines in your private copy. For SONiC these numbers refer to rows. If you can reproduce the problem with invented values, [share that small example](../CONTRIBUTING.md#share-a-production-example).

Some files contain a one-time operation, a saved editing session or a policy for a controller. The regular audit still returns exit status 1 for these files. Look in `issues` for a separate check that can read the whole file. Use your file in place of `input.cfg`.

| Issue | What the file contains | Offline check |
|---|---|---|
| `separate-capture-setup` | [Packet capture settings](capture-plan.md) | `rosetta audit-operation capture-setup iosxe input.cfg` |
| `separate-change-marker` | [An EOS session opener or NX-OS checkpoint](change-marker.md) | `rosetta audit-operation change-marker eos input.cfg` |
| `separate-eos-session` | [A named EOS session with edits and an explicit ending](eos-session.md) | `rosetta audit-eos-session input.cfg` |
| `separate-xr-session` | An IOS XR configuration ending with one plain `commit` | `rosetta audit-xr-session input.cfg` |
| `separate-sdwan-session` | [A managed IOS XE editing session](managed-bootstrap.md) | `rosetta audit-sdwan-session input.cfg` |
| `separate-controller-policy` | [A Catalyst SD-WAN Controller policy](controller-policy.md) | `rosetta audit-controller input.cfg` |

For capture settings, replace `iosxe` with `ios` or `iosxe_sdwan` as appropriate. For a Nexus checkpoint, replace `eos` with `nxos`. These commands read files offline. They never start a capture, commit a change or activate a policy. A policy can still require missing lists or external tags. For IOS XR, `explicit_commit` means the file contained the command. Only a device can confirm whether a change took effect.

Other warnings need a closer look at the source or device.

| Issue | What to verify |
|---|---|
| `nxos-checkpoint-format-unrecognized` | Compare the [checkpoint name and description](change-marker.md) with the allowed syntax for that release. |
| `ios-otv-check-image-support` | Verify the exact platform and image. The [IOSv example](../fixtures/hardware/ios.json) tests rejection. |
| `managed-urpf-check-device-readback` | Compare the Manager preview with both [device configuration views](managed-urpf.md#compare-saved-device-views). An apparently successful push can omit the setting. |

An empty `issues` list with `accepted: false` means Rosetta has no more specific guidance. Keep the original file intact while investigating.

## Result meaning

`input_round_tripped` is true when the complete input parses and `translate` accepts the resulting candidate with its strict representation check. `accepted` also requires every independently checked unit to pass. The overall status is `empty`, `accepted`, `context-dependent`, `review-required`, `unsupported`, or `invalid`.

The `issues` field contains static codes only. Empty inputs require review. For SONiC OSPF, a whole-file [template hazard](sonic-frr.md) also prevents acceptance, even when all tables round-trip. The table counts continue to measure representation separately. A successful check does not verify a daemon or its template selection.

The possible outcomes for each section are listed below.

- An `accepted` unit parses and round-trips by itself.
- A `context-dependent` unit needs another section for a successful round trip. The full input passed.
- An `unsupported` unit failed both the independent and complete checks.
- An `invalid` unit failed syntax inspection.

Any non-accepted unit makes `accepted` false, including a context-dependent unit. Unsupported input is still counted and reported.

CLI units are top-level stanzas, including their indented children. Bounds are 1-based physical line numbers. A multiline banner remains inside its complete source range, so banner body lines are not mistaken for separate commands. VyOS units are contiguous runs of `set` or `delete` commands with the same first path token. Their bounds are physical line numbers. SONiC units are CONFIG_DB tables. Bounds are 1-based flattened entry indices from `inspect`.

## Limits

Audit acceptance only means the existing typed parser and renderer can represent the input without information loss under their current profile. It does not verify device software, hardware, commit behavior, live state, service convergence, or dataplane behavior. A context-dependent unit is intentionally surfaced instead of independently certified. Blank lines, comments, and CLI structural terminators that `inspect` discards do not become units. Invalid overall syntax produces an `invalid` result with zero units when safe source boundaries cannot be determined.
