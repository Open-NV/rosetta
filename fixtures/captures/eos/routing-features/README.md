# cEOSarm Lab routing feature trials

## Trial one

[Recorded results](trial-1.json) on the SHA-512 checked 4.35.8M archive
used the [v1 plan](../../../../lab/eos/campaign/routing-cases-v1.json)
at revision `f929af4`. Run `bash lab/eos/run.sh campaign-routing` after the
[local setup](../../../../lab/eos/). The isolated container used one CPU
and 3 GiB, with no host networking. It shut down before the next OS started.

| Case | What the CLI and running configuration established | Still open |
|---|---|---|
| BFD | Loopback30 retained the requested transmit, receive and multiplier settings | Peer, negotiation and failure detection |
| IS-IS | All eight expected statements matched in their own sections, including the passive loopback and IPv4 family | Adjacency and route exchange |
| NAT44 | Both ACL lines matched. The next command returned a prompt outside the expected NAT profile mode. The overload command was skipped. | Exact CLI mode, profile storage, attachment and translated traffic |

The third case is incomplete. A prompt mismatch alone gives no evidence
of a vendor rejection. The running configuration projection stores only
allowlisted, scope-checked lines. The report keeps no raw prompt or transcript.
