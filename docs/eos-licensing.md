# Is MACsec actually protecting the link?

On cEOSarm-lab 4.35.8M, the switch reported an enabled license with **zero secured interfaces**. The license indicator stayed enabled after the test profile was removed. A saved profile and an enabled license alone cannot tell you whether an Ethernet port is protected.

## Compare a configuration with two status readings

Use two consecutive outputs of `show mac security status` from the same switch. Use the complete set of MACsec policies and attachments, since the command returns switch-wide counts. Remove prompts, command echoes and sensitive material. The [example files](../fixtures/supplements/eos-license/) use synthetic values and contain no key material.

```sh
cases=fixtures/supplements/eos-license
rosetta check-eos-macsec-status "$cases/pair.cfg" \
  --status "$cases/ready.txt" --repeat "$cases/missing-port.txt"
```

The configuration binds one profile to two Ethernet ports. The first reading reports two secured ports and the second reports one. Rosetta returns exit code 1 with `status-changed-between-reads` and `secured-interface-count-mismatch`. For a matching example use `ready.txt` for both inputs. Exit code 0 means the totals agree with this comparison. Invalid or incomplete input returns 2.

Rosetta compares the number of distinct bound profiles and attached interfaces with both readings. It also flags missing profile definitions, disabled interfaces, a license removal request, a license indicator other than enabled or licensed, and a requested FIPS mode that is absent. A switch may count profiles differently across releases. A count discrepancy calls for investigation.

**Before deployment**, verify the actual entitlement and the per-port state at both ends of each physical link. Confirm the intended policy, key agreement, protected frame counters, encryption and behavior during a key change in an isolated hardware lab. The comparison always leaves entitlement, per-port protection and traffic unverified. See [MACsec traffic checks](macsec-traffic.md).

## What the lab showed

| Isolated guest | Observed license indicator | Other observations |
| --- | --- | --- |
| [Command help](../fixtures/captures/eos/licensing/help.json) | No change requested | Eight pairs of help queries returned recognized keywords. The import argument and entropy source lists returned no recognized keywords. The switch returned a diagnostic for the hardware entropy setting and omitted it from both reads. |
| [First profile trial](../fixtures/captures/eos/licensing/status-1.json) | Disabled initially. Changed from disabled to enabled between the two reads with the profile present. | Both reads showed the same detached profile. Active profiles and secured ports stayed at zero. |
| [Repeat with a longer startup interval](../fixtures/captures/eos/licensing/status-2.json) | Disabled through seven startup samples over 30 seconds and two baseline samples. Enabled in both reads with the profile and both after removal. | The guest retained priority 32 in profile LAB until removal. Active profiles and secured ports stayed at zero. |

No license was imported, removed or updated in these trials. The timing is an observation on this image. It does not establish what triggered the indicator. The [original results](../fixtures/captures/eos/licensing/provenance.json) retain a scoring error in the first profile trial. The initial reader required title case and the switch returned lower-case values. After correcting that comparison, the changing reading still fails. The repeat matched all six configuration and status comparisons.

To reproduce the trials, use the [verified cEOS archive](../lab/README.md#parallel-lab-batches) and run each command in a fresh guest. The help trial can return a nonzero result on this image.

```sh
python -m lab.batch --eos license-help
python -m lab.batch --eos macsec-status
```

## Read a license operation offline

Arista describes JSON license files in the [EOS Data Plane Security manual](https://www.arista.com/en/um-eos/eos-data-plane-security) and [Enterprise WAN Router guide](https://www.arista.com/en/cg-veos-router/veos-router-license-management). Check the exact product and command mode. Rosetta reads a text file containing a command. It never opens the named license file, contacts the switch or executes the command.

```sh
rosetta parse-eos-license fixtures/supplements/eos-license/import.txt > action.json
rosetta translate-eos-license action.json
```

The example command `license import flash:LAB-switch.json` becomes the following structured operation.

```json
{
  "profile": "eos",
  "action": "license-import",
  "filename": "LAB-switch.json"
}
```

The [operation model](../opennv_rosetta/yang/opennv-eos-license.yang) also supports `license update`, `show license` and `show license files`. Each input must contain exactly one command. Imports require a simple local JSON filename. Keep license files and identifiers private.

## Saved configuration and proposed changes

Check [Arista's platform licensing reference](https://www.arista.com/en/support/product-documentation/eos-feature-licensing/eos-platform-licensing) for the exact model and release. Confirm the entitlement and test the protected feature on an authorized spare switch.

The normal EOS parser distinguishes two explicit removal requests under `mac security`. It preserves `no license` and `default license` as separate `license-reset` values and warns about both. They apply to the older in-configuration MACsec license form. They do not describe removal of an installed JSON file. Never apply these examples as a way to check status. The parser rejects inline license codes.

The same EOS manual puts `entropy source hardware` under `management security`. Rosetta preserves this separately from MACsec profile settings and flags the hardware check. The virtual trial gave no evidence that a hardware source was selected.

Replay the [saved configurations](../fixtures/research/eos.json) and [six offline operations](../fixtures/supplements/eos-license/operations.json) without a switch.

```sh
python -m tools.replay_snippets --platform eos --feature Licensing --feature 'MACsec policy'
```
