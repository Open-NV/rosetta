# VyOS two-port bond and configuration history

Run this optional experiment from the repository root with a local [VyOS live image](../README.md). Wait for any earlier guest to stop first.

```sh
./lab/vyos/run.sh bond
```

The preflight checks the [candidate](candidate.set) against the pinned VyOS command definitions and Rosetta's typed model. One live ISO guest receives two virtio interfaces on separate QEMU internal hubs. The Docker container has no network and the guest has no host uplink. The input configures an active-backup bond with a documentation address, retains 25 configuration revisions and selects reload as the fallback for an unconfirmed commit.

The runner issues an ordinary commit. It requires a fresh configuration readback, checks both interface declarations against the initial state, and exports only the seven selected statements. It discards hardware IDs and powers off the transient guest. Check the actual exit status and sanitized report before recording evidence. No timed commit, watchdog reset or reboot test is performed.

This mode can test syntax and running state. Proving active-backup failover requires an independent path and controlled link loss. LACP negotiation needs a separate test with a suitable partner.

## Recorded trial

The [first trial](../../../fixtures/captures/vyos/bond/) used the rolling 2026.12.24-0014 live image. The initial export stopped because the image listed bare Ethernet interfaces. The original filter required hardware IDs. Rechecking the same private transcript after correcting that assumption confirmed both port names before and after the commit, each input command in order, and all seven values in the running configuration. Readback preserves guest quoting and uses input order. The raw transcript was then removed.

The checker accepts a pair of bare names or two distinct hardware IDs. In either case, both initial rows must match the final rows exactly after tokenization. Mixed formats, missing members, extra settings and ambiguous commands stop the export. The [record](../../../fixtures/captures/vyos/bond/provenance.json) distinguishes the original recording time from the subsequent sanitization.

A [separate four-port guest](../failover/) exercised the same candidate and measured reachability after a member change.
