# VyOS two-port bond and configuration history

Run this optional experiment from the repository root with a local [VyOS live image](../README.md). Wait for any earlier guest to stop first.

```sh
./lab/vyos/run.sh bond
```

The preflight checks the [candidate](candidate.set) against the pinned VyOS command definitions and Rosetta's typed model. One live ISO guest receives two virtio interfaces on separate QEMU internal hubs. The Docker container has no network and the guest has no host uplink. The input configures an active-backup bond with a documentation address, retains 25 configuration revisions and selects reload as the fallback for an unconfirmed commit.

The runner issues an ordinary commit. It requires a fresh configuration readback, checks both interface identities against the initial state, and exports only the seven selected statements. It discards hardware IDs and powers off the transient guest. Check the actual exit status and sanitized report before recording evidence. No timed commit, watchdog reset or reboot test is performed.

This mode can test syntax and running state. Proving active-backup failover requires an independent path and controlled link loss. LACP negotiation needs a separate test with a suitable partner.
