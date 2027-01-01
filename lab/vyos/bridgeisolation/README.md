# VyOS bridge member isolation qualification

This bounded guest experiment uses `br70` with VyOS members `eth0` and `eth1`.
QEMU connects each member to a separate guest-only hub. `eth2` and `eth3` are
namespace peers on those hubs. The candidate configures the bridge and both
members. The probe measures delivery in both directions at baseline, after
isolating `eth0`, after isolating both members, and after deleting both
isolation settings. Each transition uses native commands such as
`set interfaces bridge br70 member interface eth0 isolated`.

Expected delivery vectors, ordered A-to-B then B-to-A, are shown below.

| Stage | Expected |
| --- | --- |
| baseline | `1 1` |
| only eth0 isolated | `1 1` |
| both isolated | `0 0` |
| restored | `1 1` |

The [first trial](../../../fixtures/captures/vyos/bridgeisolation/trial-1.json)
used VyOS rolling 2026.12.24-0014. All four stages matched. The guest
checked bridge membership and isolation flags after each commit before
issuing one IPv4 ping per direction. The guest had no external network and
removed its test namespaces before exit. A missing reply on its own cannot
establish how the bridge handled other traffic.

## Repeat the trial

Use a terminal with the signed VyOS ISO and local runner described in the
[VyOS lab instructions](../README.md). The launcher prompts for the live
ISO console password. Keep the password and raw console output private.

```sh
python -m lab.batch --vyos bridgeisolation
```

Add an EOS or SONiC campaign to run alongside VyOS when Docker has enough
capacity. The first trial used two scripts copied into a local runner.
The current launcher mounts those scripts read-only from this checkout
so edits do not require rebuilding the runner. To build the runner and run
the trial on its own, use `bash lab/vyos/run.sh bridgeisolation`.
