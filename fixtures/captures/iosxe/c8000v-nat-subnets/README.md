# Static network NAT on Catalyst 8000V

One isolated IOS XE 17.18.5 router received [four independent network mappings](../../../../lab/c8000v/nat-subnets.psv). None was present in the baseline. The lab compared individual configuration lines in five scans. Every scan found the same three lines. The [saved results](trial-1/projection.psv) include the final two scans.

| Command form | Console response | Both readings |
|---|---|---|
| `192.0.2.64 203.0.113.128 /26` | Accepted | Same line |
| `192.0.2.0 203.0.113.0/27` | Rejected | Absent |
| `192.0.2.32 203.0.113.32 /28 extendable` | Accepted | Same line |
| `192.0.2.48 203.0.113.48 /29 stateless` | Accepted | Same line |

The command prefix is `ip nat inside source static network`. Use a space before the slash on this profile. The rejected row used a different block and length, so the trial does not isolate whitespace as the only variable. Rosetta flags the compact form and records the failure for future comparisons.

Each saved row gives the command ID, CLI result, baseline and two readings. The [trial record](trial-1/provenance.json) includes the image version, file checksums and scan results. No interface configuration, packets, live translations or restart persistence were checked in this run. The [partner handoff checks](../../../../docs/nat44.md#translate-a-whole-partner-subnet) use synthetic flows offline.

From the repository root, replay the saved settings without a VM.

```sh
python -m lab.c8000v.replay_nat_subnets fixtures/captures/iosxe/c8000v-nat-subnets/trial-1/projection.psv
```

The [lab instructions](../../../../lab/c8000v/README.md#static-network-nat) explain how to repeat the trial with a licensed image.
