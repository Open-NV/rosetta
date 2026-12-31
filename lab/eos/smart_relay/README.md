# Which address does Arista EOS send to the DHCP server?

On cEOSarm-lab 4.35.8M, turning on smart relay changed the gateway address after three unanswered requests. Explicitly disabling it on Ethernet2 kept all requests on the primary address, even when smart relay was enabled globally.

A simulated client on Ethernet2 sent seven DHCPDISCOVERs two seconds apart for each test. We used a fresh client identity and transaction ID for each row. The helper on Ethernet3 answered ARP for `203.0.113.2` and recorded the gateway field (`giaddr`). It sent no DHCP offers.

| Setting | Requests 1 to 3 | Requests 4 to 6 | Request 7 |
| --- | --- | --- | --- |
| Initial defaults | Primary | Primary | Primary |
| Globally enabled | Primary | Secondary | Primary |
| Disabled on Ethernet2 | Primary | Primary | Primary |
| Interface restored to the global default | Primary | Secondary | Primary |
| Global default off, Ethernet2 enabled | Primary | Secondary | Primary |

The primary address was `192.0.2.1`. The secondary was `198.51.100.1`. The [recording](../../../fixtures/captures/eos/smart-relay/observations.json) shows exactly one matching forwarded request for each send. We compared the client address, transaction ID, elapsed seconds, destination and DHCP message type. The [worker](worker.py) saved counts and gateway labels only.

Two selected configuration reads agreed at each step, including the final reset to the starting configuration. We did not send another request after that reset. The status query yielded no recognized smart relay line, so the empty status objects carry no evidence. Lease assignment, renewals, restart behavior, multiple secondary addresses and physical switches remain open.

## Replay and repeat

The [first](../../../fixtures/captures/eos/smart-relay/attempt-1/provenance.json) and [second](../../../fixtures/captures/eos/smart-relay/attempt-2/provenance.json) attempts ended before a traffic report was available. The [completed trial](../../../fixtures/captures/eos/smart-relay/provenance.json) verified that the container was isolated and that both ends of all four Ethernet pairs stayed inside it. This lets the test check the connections directly, even when EOS creates an internal route with a zero destination.

Run the following offline tests on the repository copy.

```sh
python -m pytest -q tests/opennv/test_eos_smart_relay.py tests/opennv/test_eos_smart_relay_worker.py
```

For a live repeat, follow the [local cEOS setup](../README.md), stop other network OS guests and use a fresh private cache. Run `bash lab/eos/run.sh smart-relay`. The [probe](probe.py) uses one disposable switch with no external network and no host mounts. Use [DHCP address selection](../../../docs/dhcp-address-selection.md) to compare platform syntax and the checks Rosetta can run offline.
