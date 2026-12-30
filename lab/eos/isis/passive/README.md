# EOS IS-IS passive peer trial

With the pinned cEOSarm-lab 4.35.8M image installed and the shared lab slot
empty, run `bash lab/eos/run.sh isis-passive` with a fresh private
`ROSETTA_CACHE_DIR`. The launcher removes its own guest on exit.

The trial starts with the [fixed IS-IS baseline](../../campaign/isis-peer-v1.json).
The existing peer setup moves the internal labdata0 endpoint into a private
namespace in the offline container. One synthetic Level 2 peer and Ethernet1
stay connected while the test applies the [documented EOS passive settings](https://www.arista.com/en/um-eos/eos-is-is).

| Stage | Change | Required observation |
| --- | --- | --- |
| Baseline | Active Ethernet1 | Level 2 peer present |
| Interface passive | `isis passive` under Ethernet1 | Passive readback and no neighbor |
| Interface recovery | `no isis passive` | Peer returns |
| Process passive | `passive ethernet 1` under the IS-IS process | Passive readback under Ethernet1 and no neighbor |
| Process recovery | `no passive ethernet 1` | Peer returns |

The synthetic peer sends [three-way IS-IS hellos](https://www.rfc-editor.org/rfc/rfc5303)
about once a second with a nine-second hold time. Active samples must stay
up for eleven seconds. Each passive check samples the neighbor table over
twenty seconds, requires at least fourteen peer sends on a live link, and
fails on a received EOS hello during that window. The neighbor must stay
absent after its first observed removal. Only then does the synthetic peer
reset its handshake to wait for a fresh hello on recovery.

The observer retains only the scoped Ethernet1 lines, neighbor presence
samples, check results, case IDs, hashes and timing metadata. Raw CLI
output and packet bytes are discarded. No route or traffic forwarding
qualification follows from the adjacency check.
