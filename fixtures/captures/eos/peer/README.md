# IPv4 BGP exchange and withdrawal

This run reused the exact [19-line command stream](../routing/candidate.txt) and cEOSarm-lab 4.35.8M archive identified in [routing provenance](../routing/provenance.json). That earlier run ended after configuration readback. The [new capture](readback.json) is from a fresh guest with a reference peer inside a separate network namespace. Both endpoints and all advertised prefixes are synthetic. Docker networking was disabled. The guest was removed on exit.

The measured sequence was an OPEN and KEEPALIVE exchange, selection of the peer's prefix via 192.0.2.102, receipt of EOS's own announcement by the peer, then removal of the peer's route while the EOS-originated route remained selected. The first two table rows are filtered CLI output. The withdrawal field is the runner's summary of a subsequent table query. Absence alone or an empty response fails this check.

Reproduce with the [peer runner](../../../../lab/eos/peer/). This covers one IPv4 session in the default VRF. It leaves forwarding, route policy, failover timing, other families, scale and persistence open.
