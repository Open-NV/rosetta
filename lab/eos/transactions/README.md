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

The [Arista session guide](https://www.arista.com/en/um-eos/eos-session-management-commands) describes the snapshot and commit behavior. The opener matches the [offline change marker](../../../docs/change-marker.md) in [the EOS research set](../../../fixtures/research/eos.json). Session actions belong to the disposable lab. Rosetta's offline parser continues to reject commit and abort as device configuration. One CLI connection performed the operations in order. These two tests leave parallel operators, startup persistence and other releases open. A [separate trial](#timed-commit-and-confirmation) checked timed rollback.

The [offline test](../../../tests/opennv/test_eos_transaction_probe.py) checks the selected states, command outcomes, capture digests and opener. The [history index](../../runner-history.json) binds both records to their launcher and probe revision. Output hashes permit comparison without publishing the console stream. Only fixed state labels leave the guest log.

## Repeat the experiment

Use a locally licensed archive and checksum as described in the [EOS lab guide](../README.md). With other network OS guests stopped, use a fresh cache for each trial.

```sh
cache=$(mktemp -d)
ROSETTA_CACHE_DIR="$cache" bash lab/eos/run.sh transactions
```

Inspect `captures/transactions/observations.json` under that cache. Check all eight stages, including the preflight and cleanup. Completion alone does not establish the stale session result. The launcher removes its guest before returning.

## Timed commit and confirmation

One isolated cEOSarm 4.35.8M guest tested two 30-second changes. The [runner](timed.py) set a description on Ethernet7 before opening either session. At each step it read each port twice. Both reads agreed in all seven stages. All 50 commands returned the expected prompts. The [record](../../../fixtures/captures/eos/timed-session/trial-1/observations.json) includes only selected states, elapsed times, command outcomes and output hashes. The [source record](../../../fixtures/captures/eos/timed-session/trial-1/provenance.json) identifies the image and code revision.

| Stage | Ethernet6 | Ethernet7 |
|---|---|---|
| Initial | No description | No description |
| Before sessions | No description | LAB-SESSION-NORMAL |
| First change active | LAB-SESSION-STAGED | LAB-SESSION-NORMAL |
| After the first deadline | No description | LAB-SESSION-NORMAL |
| Second change active | LAB-SESSION-COMMITTED | LAB-SESSION-NORMAL |
| After confirmation and the second deadline | LAB-SESSION-COMMITTED | LAB-SESSION-NORMAL |
| Cleanup | No description | No description |

The first repeated read finished 548 ms after sending the timer command. In the second trial phase the read finished at 407 ms and the named confirmation returned at 452 ms. The final reads began at least 38 seconds after each timer command returned. These observations bound the change in state. They cannot establish the exact instant of rollback. The second port was already set before both sessions opened. This does not demonstrate protection against an edit made later by another writer.

Use a locally licensed archive and checksum as described in the [EOS lab guide](../README.md). Run from the project root.

```sh
python lab/batch.py --eos timed-session
```

The launcher checks the image and removes its own guest. Inspect `eos/captures/timed-session/observations.json` under the private run directory. The [offline examples](../../../docs/eos-session.md) exercise both transcripts without using Docker. Reboot persistence, packet forwarding, competing writers during the timer and physical switches still need tests.
