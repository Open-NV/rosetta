# Review an Arista EOS change before committing it

A named session starts with a copy of the running configuration. If someone changes another port while you edit, your commit can erase that change. We reproduced this twice on [virtual EOS](../lab/eos/transactions/README.md). Save a complete copy of the running configuration when the session opens and another just before committing. If they differ, review the changes and rebuild the session from a fresh copy.

## Try a saved example

Create a local file named `session.txt` with this transcript. All three Rosetta commands below work offline. The transcript contains an action that would change a switch if run on one.

```text
configure session LAB-EXPIRE
interface Ethernet6
description LAB-SESSION-STAGED
exit
commit timer 00:00:30
```

```sh
rosetta parse-eos-session session.txt > session.json
rosetta translate-eos-session session.json > restored.txt
rosetta audit-eos-session session.txt
```

The [saved model](../fixtures/sessions/eos.json) contains the port and its description under `candidate` in Rosetta’s device YANG model. The session record keeps the name, decision, timer and any later confirmation separate. Here `boundary` is `commit-timer`, `timer_seconds` is 30 and `follow_up` is null. The restored file contains the original timer command. Rosetta never adds confirmation on its own.

Python callers can use `parse_eos_session`, `render_eos_session` and `audit_eos_session` from `opennv_rosetta`. The audit takes optional `baseline` and `current` byte strings.

## Check for changes by another operator

```sh
rosetta audit-eos-session session.txt --snapshots opening.cfg current.cfg
```

| Result | Meaning |
|---|---|
| `changed` | The files differ. Stop and review the intervening change. The command exits with status 1. |
| `unchanged` | The supplied bytes match exactly. Another writer could still change the device. |
| `unavailable` | No snapshots were supplied. Rosetta checked only the transcript. |

Invalid inputs return status 2. An accepted transcript with matching or omitted snapshots returns 0. Every result keeps `deployment_blocked` set to true. The audit cannot establish that the files came from the same switch, were complete or were collected at the right time. Use the same collection method for both files. Even a timestamp or a line ending can cause a difference. Use an exclusive change window to control other writers.

The audit prints only the decision, timing and review details. The input files, parsed JSON and restored transcript can contain sensitive data. Keep them private. [Contribute a small example with invented values](../CONTRIBUTING.md#share-a-production-example) if you find an unsupported variation.

## Which decisions can Rosetta read?

| Saved ending | What it records |
|---|---|
| `end` | Leave the session pending. |
| `end` followed by `configure session NAME abort` or `configure session NAME commit` | Discard or commit that same session by name. |
| `abort` or `commit` in session mode | Record an explicit decision there. |
| `commit timer HH:MM:SS` | Apply temporarily. Without confirmation, EOS can reverse it. |
| A timed commit followed by `configure session NAME commit` | Record an explicit confirmation for that session. Only the switch can verify whether it arrived in time. |

Use a named opener and one command per line. Leave each interface or other submode with `exit` before another block or an inline decision. A final `end` can also leave the last submode directly. The checker accepts a single level of supported EOS settings and compares the regenerated command order. It rejects nested submodes, mixed sessions, unknown commands, reordered edits and missing decisions. An opener by itself belongs to the [change marker checker](change-marker.md). Use two digits per timer field and a nonzero total duration. Minutes and seconds must be below 60. Only 30 seconds was exercised here.

## What we tested

On cEOSarm 4.35.8M, Ethernet6 returned to its prior setting after the first timer expired. A second change confirmed by name stayed in place past the deadline. Ethernet7 kept its existing description both times. See the [measurements and repeat instructions](../lab/eos/transactions/README.md#timed-commit-and-confirmation).

The first two [examples](../fixtures/sessions/eos.json) follow that experiment. The discard, apply and stale examples follow the earlier named-session trials. The other examples exercise saved command sequences for VLANs, routed and switched Ethernet ports, BGP, static routing and system settings. Those variations have offline checks only. They are counted separately from persistent device settings. Run them with `python -m tools.replay_snippets --platform eos --feature 'Configuration transactions'`.

Arista documents the snapshot behavior in [Configuration Sessions Overview](https://www.arista.com/en/um-eos/eos-configuration-sessions-overview) and the timer in [Session Management Commands](https://www.arista.com/en/um-eos/eos-session-management-commands#commit-timer). Confirm syntax and limits for the exact software release.
