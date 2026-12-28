# VyOS NTP over PTP

The [VyOS NTP guide](https://docs.vyos.io/en/rolling/configuration/service/ntp.html#ntp-over-ptp) describes how chrony can encapsulate NTP packets in PTP. Both ends need compatible transport. This setting does not turn VyOS into an IEEE 1588 clock or establish SyncE support.

Rosetta preserves the global enable, an optional port from 1 through 65535 and the per-server encapsulation and preference settings. The default port remains implicit. An ordinary server can coexist with a server using encapsulation. A server selecting encapsulation requires the global transport. [Offline tests](../../../tests/opennv/test_vyos_ntp_ptp.py) check the five synthetic examples, dependent options, invalid ports and rejection on other profiles.

## Isolated configuration check

Run `bash lab/vyos/run.sh ntpptp` from the project root using the [VyOS lab prerequisites](../README.md). The runner checks the hash, syntax paths and typed round trip of the [four settings](candidate.set), boots the signed image with no external network, reads the initial configuration, commits and reads the result. Only the two documentation addresses are selected. The sanitizer checks for overlap and rejects new, missing or changed NTP settings outside the plan. Unrelated boot defaults stay private. The guest is discarded without saving configuration. Run a single guest at a time.

The two addresses are placeholders. This phase has no peer or host uplink. Verify actual transport, synchronization, hardware timestamps and accuracy separately on compatible isolated Ethernet systems. A configuration readback is insufficient evidence for all four.

## Result

[Trial 1](../../../fixtures/captures/vyos/ntpptp/trial-1.json) on VyOS 2026.12.24-0014 rolling returned all four settings. The [sanitized readback](../../../fixtures/captures/vyos/ntpptp/running-readback.set) and [provenance](../../../fixtures/captures/vyos/ntpptp/provenance.json) are covered by [regression tests](../../../tests/opennv/test_vyos_ntpptp_lab.py). No hardware or time synchronization result is inferred.
