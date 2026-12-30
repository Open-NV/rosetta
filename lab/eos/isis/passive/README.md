# IS-IS passive changes on one cEOS Ethernet link

The [Arista IS-IS manual](https://www.arista.com/en/um-eos/eos-is-is)
describes process-level passive settings and their removal. This experiment
checks what one 4.35.8M guest actually stored on its Ethernet1 interface
and what happened to a synthetic Level 2 point-to-point neighbor.

With the pinned cEOS image installed and the lab slot free, run
`ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh isis-passive`
from the repository root. The [fixed baseline](../../campaign/isis-peer-v1.json)
is applied to a fresh, disconnected guest each time. A private namespace
inside the same container runs an [IIH peer](worker.py). It advertises a
nine-second hold time, checks the extended three-way handshake and sends
one hello per second while measuring. All observations below concern this
single process, address family, interface and release.

## What constitutes a pass

1. Start with an empty neighbor table. Observe the correct peer Up, then
   check stability over 11 seconds. Require the configured IPv4 address,
   activation, metric 45 and point-to-point network type.
2. Set `isis passive` on the interface. Read the complete selected interface
   block. Require an absent neighbor for the final three samples of a
   20-second window, with no reappearance after loss. Require at least 14
   peer transmissions and no received EOS hellos in that window.
3. Use `no isis passive` on the interface. Require the active configuration,
   another handshake and another 11 seconds of stable Up samples.
4. Repeat the passive check using `passive ethernet 1` under the process.
   Check that EOS stores the setting on the interface. Remove it using
   `no passive ethernet 1` under the process and check recovery independently.

The peer arms before the configuration change so a transition to Down can
be distinguished from traffic observed during measurement. Any matching
hello in the measured quiet window fails it. The peer resets its circuit
state only after the quiet window. This permits a fresh handshake on
recovery without restarting the guest. The tests exercise no LSP database
synchronization, route installation, forwarding or persistence.

## Trial history

The [captures](../../../../fixtures/captures/eos/isis/passive/) include the
baseline commands and their selected readback, a restricted observation
file and a record of the exact runner and image. The [campaign ledger](../../../../inventory/eos-campaigns.psv)
counts the two baseline CLI cases from each guest. Peer transitions are
checked separately, including incomplete and mismatched outcomes.

| Run | Observation |
| --- | --- |
| [1](../../../../fixtures/captures/eos/isis/passive/trial-1/observations.json) | Active baseline passed. The first expiry check stopped with an unspecific error. |
| [2](../../../../fixtures/captures/eos/isis/passive/trial-2/observations.json) | The observer received a Down event when it expected the quiet window to begin. |
| [3](../../../../fixtures/captures/eos/isis/passive/trial-3/observations.json) | Both passive windows and interface recovery passed. The process reset differed from the active baseline. |
| [4](../../../../fixtures/captures/eos/isis/passive/trial-4/observations.json) | Missing interface configuration after the process reset. Both passive windows and interface recovery passed. |
| [5](../../../../fixtures/captures/eos/isis/passive/trial-5/observations.json) | Both reads after `no passive ethernet 1` lacked `isis enable EOS-ISIS-LAB`. The IPv4 address, metric and network type remained. |
| [6](../../../../fixtures/captures/eos/isis/passive/trial-6/observations.json) | Both passive windows and both restorations passed when clearing passive mode under Ethernet1. |

The alternate run uses
`ROSETTA_CACHE_DIR="$(mktemp -d)" bash lab/eos/run.sh isis-passive-interface-reset`.
It changes only the final reset in the sequence above. After setting
`passive ethernet 1` under the router, it enters Ethernet1 and issues
`no isis passive`. The interface retained `isis enable EOS-ISIS-LAB`.
The peer completed a new handshake and the EOS neighbor was Up through
the final 11-second observation. Confirm this behavior on the intended
image and topology before relying on the reset.

Run `python -m pytest -q tests/opennv/test_eos_isis_passive_*.py` to
[replay the captures](../../../../tests/opennv/test_eos_isis_passive_capture.py)
and check the worker and observer without a guest. The negative regression
uses the two actual projections from trial five. Rosetta cannot compare
the orphaned metric and network type as an active attachment.
