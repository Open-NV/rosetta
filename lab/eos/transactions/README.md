# EOS named session results

**A stale session removed an intervening edit to a different port in both trials.** Recheck the running configuration against the original snapshot before committing. If the baseline has changed, discard the stale session, review the intervening changes and prepare a fresh candidate. A read alone cannot prevent another writer from changing the switch during that check.

[Trial 1](../../../fixtures/captures/eos/transactions/trial-1.json) and [trial 2](../../../fixtures/captures/eos/transactions/trial-2.json) used separate, sequential cEOSarm-lab 4.35.8M guests. Each guest had a single CPU and isolated Ethernet ports. The [probe](probe.py) issued 58 commands per trial. It read each selected interface twice at each step. The table shows the explicit running descriptions. All repeated reads agreed.

| Step | Ethernet6 | Ethernet7 |
|---|---|---|
| Fresh guest | Absent | Absent |
| Stage `LAB-SESSION-STAGED` in LAB-CHECK and leave the session | Absent | Absent |
| Abort LAB-CHECK by name | Absent | Absent |
| Stage a description in LAB-COMMIT and leave the session | Absent | Absent |
| Commit LAB-COMMIT by name | LAB-SESSION-COMMITTED | Absent |
| Stage Ethernet6 in LAB-STALE, leave, then change Ethernet7 in ordinary configuration mode | LAB-SESSION-COMMITTED | LAB-SESSION-NORMAL |
| Commit LAB-STALE by name | LAB-SESSION-SNAPSHOT | Absent |
| Remove both descriptions | Absent | Absent |

The [Arista session guide](https://www.arista.com/en/um-eos/eos-session-management-commands) describes the snapshot and commit behavior. The opener matches the [offline change marker](../../../docs/change-marker.md) in [the EOS research set](../../../fixtures/research/eos.json). Session actions belong to the disposable lab. Rosetta's offline parser continues to reject commit and abort as device configuration. One CLI connection performed the operations in order. This test leaves parallel operators, startup persistence, timed rollback and other releases open.

The [offline test](../../../tests/opennv/test_eos_transaction_probe.py) checks the selected states, command outcomes, capture digests and opener. The [history index](../../runner-history.json) binds both records to their launcher and probe revision. Output hashes permit comparison without publishing the console stream. Only fixed state labels leave the guest log.

## Repeat the experiment

Use a locally licensed archive and checksum as described in the [EOS lab guide](../README.md). With other network OS guests stopped, use a fresh cache for each trial.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh transactions
```

Inspect `captures/transactions/observations.json` under that cache. Check all eight stages, including the preflight and cleanup. Completion alone does not establish the stale session result. The launcher removes its guest before returning.
