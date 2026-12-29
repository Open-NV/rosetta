# Replaying a must-secure Ethernet traffic test

The [example](../fixtures/macsec-variants/must-secure-traffic.json) contains
**synthetic** counters for the autonomous XE fallback endpoint A and Nexus
endpoint B. The two configurations are in the [pair matrix](../inventory/macsec-pairs.csv).
This is a test of the report checker. No physical switch, key or live packet
was used to create these numbers.

From the checkout with Rosetta installed, run

```sh
python -m tools.macsec_traffic fixtures/macsec-variants/must-secure-traffic.json
python -m pytest -q tests/opennv/test_macsec_traffic.py
```

The [checker](../tools/macsec_traffic.py) binds each side to a fixture ID and
the SHA-256 of its exact UTF-8 native fragment, including the final newline
if present. Use the hashes in the matrix. A changed fixture requires review.
The checker repeats the pair comparison, requires an explicit common cipher
and requires both sides to say `must-secure`. Fourteen of the 153 unordered
pairs meet those conditions. They involve autonomous and managed IOS XE,
NX-OS and IOS XR. Tests try both orientations of each eligible pair and
reject the other 139. Cross-platform and Manager reviews remain open.

## Recording an observation

Use an isolated, quiet, full-duplex Ethernet link. Keep the exact equipment,
image versions, licenses, physical port mappings, private key provisioning,
traffic generator logs, time intervals and raw output in the private lab
record. Confirm that the installed configuration matches the referenced
fragment. An attached Manager policy needs its own preview and device
readback. Do not put secrets or console output in the summary.

Take three stable measurements in order. Keep both physical carriers up.
For each direction, measure a known reference burst at the independent
monitor immediately before and after **every** test interval. Record
`reference_before` and `reference_after` as pairs of sent and observed
reference counts. Each must be positive and equal. Use the same monitoring
path and keep reference traffic outside the measured test bursts. The
reference checks cannot establish uninterrupted instrument health.

| Phase | Both endpoints | Expected marked user traffic in each direction |
|---|---|---|
| `secured` | Secure session with the agreed cipher | Every offered frame arrives, encrypted TX and peer validated RX both advance by that count |
| `unsecured` | Secure session absent on both sides, cipher set to JSON `null` | Offer a nonempty burst. No marked frames arrive and both protected counters stay unchanged |
| `restored` | Secure session restored with the agreed cipher | Repeat the protected test with fresh baselines |

Limit observations to identifiable **user data**. Management protocols can have
exceptions, as described for LLDP in the [NX-OS MACsec guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/security/cisco-n9000-series-nx-os-security-configuration-guide-release-107x/m-configuring-macsec.html).
The [Cisco counter reference](https://www.cisco.com/c/en/us/td/docs/optical/ncs1014/26xx/configuration/guide/ncs1014-config-guide-26xx/macsec-for-oxp/macsec-performance-and-statistics-on-oxp2-k9-line-card.html) explains encrypted transmit
and accepted receive counters on one platform. Establish the corresponding
measurement scope on the actual equipment before using this procedure.

Each direction carries the number of distinct marked frames offered and
delivered, the number seen in clear on the monitored link, and two pairs
of absolute counter samples taken before and after the burst. Also record
`encrypted_seen` from the link monitor. On the isolated test link, match the
number of encrypted user frames to the expected count for that phase.
Do not try to identify an encrypted frame from its payload. For
`left_to_right`, take `encrypted_tx` at the left transmitter and
`validated_rx` at the right receiver. Reverse the endpoints for
`right_to_left`. Count no unrelated traffic. Use fresh samples after a
session change. A reset, wrap, association change or missing counter within
a burst makes that measurement inconclusive. Read the local event history
for each endpoint. Record `counter_resets`, `counter_wraps` and
`association_changes` within each measurement. These counts must all be zero.
Two final counter values alone cannot detect an intervening change that
leaves a plausible positive delta. Never enter a zero for a missing
observation. The monitor must report zero drops and zero marked
frames in clear.

## Interpreting the result

Use `source` equal to `lab-summary` for an actual sanitized observation.
The source is self-reported. Only the fields in the example are accepted.
The limit is 16 KiB of ASCII JSON with unique keys. Exit 0 means the recorded
windows were consistent. Exit 1 rejects the report. Exit 2 indicates an
invocation or file access problem. Every successful result preserves the
pair review codes and returns `hardware_qualified: false`.

This check cannot establish authenticity, key rotation, fallback operation,
transition leakage, replay protection, line rate or reboot persistence. Use
the [hardware qualification sequence](macsec.md#qualification-sequence)
for the remaining checks. A local replay never edits the public evidence
ledger.
