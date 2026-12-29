# Recheck hardware and controller observations

Use one private register per lab target and trial. Keep the register and the
evidence it references outside the repository. From a checkout, run these
commands with a new path in a private directory.

```sh
register="$HOME/rosetta-lab/edge-macsec.csv"
python3 -m tools.field_checks "$register" --platform iosxe --feature 'MACsec forwarding'
```

Review the platform, assumptions and verification procedure before testing.
For MACsec, check [peer compatibility](macsec-pair.md) and [traffic evidence](macsec-traffic.md).
Record the exact line card and port capabilities with the supporting evidence.
A matching policy readback alone leaves encrypted forwarding unverified.

Keep the original header, all selected rows and the first 15 columns intact.
Leave an unattempted row blank in the final seven columns. For an attempted
case use these fields.

| Column | Entry |
|---|---|
| `test_release` | Exact software build, including the controller release where applicable |
| `sku` | Target hardware model or controller platform |
| `result` | `pass`, `fail` or `blocked` for the listed verification procedure |
| `sanitized_evidence_ref` | Private reference to a sanitized observation or blocker record |
| `rollback_verified` | `yes` only after confirming recovery, otherwise `no` |
| `date` | Calendar date in `YYYY-MM-DD`, no later than the local day |
| `notes` | Optional observations or deviations |

Use plain text, without formulas or secret material. Preserve UTF-8 CSV quoting.
Repeat the export filters when checking the register.

```sh
python3 -m tools.field_results "$register" --platform iosxe --feature 'MACsec forwarding'
```

The checker rebuilds the selected cases from the current checkout, including
the native input hashes. It accepts reordered rows. It checks results locally
without opening links, sending traffic, importing records or printing free text.
JSON reports public case IDs for outstanding work and counts offline reviews
independently of the field results.

| Exit | Meaning |
|---|---|
| 0 | Every selected row reports a pass and verified rollback. |
| 1 | At least one check is pending, incomplete, invalid, failed, blocked or lacks rollback confirmation. |
| 2 | The selection, case data or CSV could not be reconciled. |

If an input, assumption, source or review changes, retain the old record with
its original Git revision and export a new one. Review the change and repeat
affected checks. The tool cannot authenticate an observation, determine if
the SKU is appropriate or establish deployment readiness. A successful check
does not grant image, hardware or production credit.
