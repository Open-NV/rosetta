# Isolated RIPv2 exchange over Ethernet

Run `lab/eos/run.sh rip-peer` from the repository root with the [verified cEOS lab image](../README.md). The runner starts one disposable cEOS guest, verifies its Docker owner and network boundary and checks the [fixed CLI plan](../campaign/rip-peer-v1.json). It moves the opposite end of the internal Ethernet pair to a guest network namespace. The peer is a small Python test helper inside that namespace. There is no external link.

| Endpoint | Address | Route used in the check |
| --- | --- | --- |
| cEOS Ethernet1 | 192.0.2.101/30 | Loopback101 at 198.51.100.1/32 |
| Guest peer on labdata0 | 192.0.2.102/30 | Synthetic partner network 203.0.113.0/24 |

The [peer](peer_worker.py) checks its private namespace, active interfaces and IPv4 addresses before joining the RIPv2 multicast group. It accepts an advertisement only from the specified Ethernet peer with the expected UDP port, RIPv2 format, live metric and exact local prefix. It sends the partner route with metric 1 and later withdraws it with metric 16. See [RFC 2453](https://www.rfc-editor.org/rfc/rfc2453.html) and the [EOS RIP guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip).

The [host check](invoke.py) requires both connected routes throughout. The partner prefix must be absent at baseline, present with a single correct RIP next hop on Ethernet1, still selected before withdrawal and absent afterwards. An invalid CLI response, unexpected origin, incorrect interface or incomplete route table fails the check. A separate file records the verified command readback. The final exchange report contains its SHA-256 and only the allowlisted observations.

The exercise measures one IPv4 control-plane exchange in the default VRF. It does not measure forwarding, authentication, policy isolation, failover, throughput, interoperability with a separate hardware implementation or RIPng.
