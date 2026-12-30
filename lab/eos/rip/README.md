# Isolated RIPv2 exchange over Ethernet

Run `lab/eos/run.sh rip-peer` from the repository root with the [verified cEOS lab image](../README.md). The runner starts one disposable cEOS guest, verifies its Docker owner and network boundary and checks the [fixed CLI plan](../campaign/rip-peer-v1.json). It moves the opposite end of the internal Ethernet pair to a guest network namespace. The peer is a small Python test helper inside that namespace. There is no external link.

| Endpoint | Address | Route used in the check |
| --- | --- | --- |
| cEOS Ethernet1 | 192.0.2.101/30 | Loopback101 at 198.51.100.1/32 |
| Guest peer on labdata0 | 192.0.2.102/30 | Synthetic partner network 203.0.113.0/24 |

The [peer](peer_worker.py) checks its private namespace, active interfaces and IPv4 addresses before joining the RIPv2 multicast group. It accepts an advertisement only from the specified Ethernet peer with the expected UDP port, RIPv2 format, live metric and exact local prefix. It sends the partner route with metric 1 and later withdraws it with metric 16. See [RFC 2453](https://www.rfc-editor.org/rfc/rfc2453.html) and the [EOS RIP guide](https://www.arista.com/en/um-eos/eos-routing-information-protocol-rip).

The [host check](invoke.py) requires both connected routes throughout. The partner prefix must be absent at baseline, present with a single correct RIP next hop on Ethernet1, still selected before withdrawal and absent afterwards. An invalid CLI response, unexpected origin, incorrect interface or incomplete route table fails the check. A separate file records the verified command readback. The final exchange report contains its SHA-256 and only the allowlisted observations.

The exercise measures one IPv4 control-plane exchange in the default VRF. It does not measure forwarding, authentication, policy isolation, failover, throughput, interoperability with a separate hardware implementation or RIPng.

## Tagged WAN and VRF checks

The [tagged-link results and commands](../../../fixtures/captures/eos/rip-tagged/) cover VLAN separation, RIPv2 policy, withdrawal, restoration and the named VRF forwarding issue. The private virtual Ethernet endpoints run inside one isolated guest. Use `rip-tagged-transition` to move both ports without RIP and check restoration. [Replay the observed routing tables](../../../docs/eos-vrf.md) offline.

## Global filters and interface overrides

Use the same verified image as above. Run each command only after the preceding guest has been removed.

```sh
bash lab/eos/run.sh rip-partner-a
bash lab/eos/run.sh rip-partner-b
```

Both [plan A](../campaign/rip-partner-a-v1.json) and [plan B](../campaign/rip-partner-b-v1.json) configure two local /32s, enable RIP on them and keep both routes connected throughout. The isolated peer sends both /25s in the same response. It withdraws both with metric 16. Plan B leaves the global maps from A installed and adds different import and export maps on Ethernet1.

| Candidate | Expected selected route | Expected live advertisement | Policy scope |
| --- | --- | --- | --- |
| A | 203.0.113.0/25 | 198.51.100.1/32 | Global maps |
| B | 203.0.113.128/25 | 198.51.100.2/32 | Ethernet1 overrides |

The runner checks all planned configuration lines in a single final snapshot before preparing the peer. An unexpected RIP selection, the other /25 or a covering /24 in a sampled route table fails the check. The peer must see at least two live advertisements of the expected /32 at least five seconds apart. Any other observed live prefix from the guest fails the filtered test. These checks do not exclude transient changes outside the observation windows. The [evidence verifier](verify_filters.py) checks the hashes, timestamps, expected routes, next hops, sample sequence and closed set of fields.

### Observed filter behavior on cEOSarm-lab 4.35.8M

**Do not rely on interface filtering on this build without verifying the actual exchange.** All scoped configuration lines matched, including the references to each route map and each prefix list. The guest still learned and advertised routes outside the intended interface policy.

| Run | Policy attached | Guest selected | Peer observed live | Result |
| --- | --- | --- | --- | --- |
| [A](../../../fixtures/captures/eos/rip-filters/exchange-a.json) | Global only | 203.0.113.0/25 | 198.51.100.1/32 | Matched |
| [D](../../../fixtures/captures/eos/rip-filters/exchange-d.json) | Global only, reversed permits | 203.0.113.128/25 | 198.51.100.2/32 | Matched |
| [B](../../../fixtures/captures/eos/rip-filters/window-b-samples.json) | Global plus Ethernet1 | 203.0.113.0/25 | 198.51.100.1/32 | Expected the opposite pair |
| [C](../../../fixtures/captures/eos/rip-filters/window-c-samples.json) | Ethernet1 only | Both /25s | Both /32s | Expected only 203.0.113.128/25 and 198.51.100.2/32 |

Plan C removes both global bindings and their definitions from B. The [three stopped attempts](../../../fixtures/captures/eos/rip-filters/stopped-attempts.json) retained the original unexpected-prefix failures. The first attempt did not distinguish between the disallowed /25 and a covering /24. The next two recorded presence in the order shown in the file. None completed the full exchange.

Use `bash lab/eos/run.sh rip-partner-c` for the interface-only strict check. To repeat the longer observation runs use `bash lab/eos/run.sh rip-window-b` and then `bash lab/eos/run.sh rip-window-c`. These runs return a failure when the policy check fails. The [sampler](window.py) waits 15 seconds after peer preparation. It checks the routing table after each of five announcements about six seconds apart. It requires a unique next hop through Ethernet1 for each selected /25, records all observed live test exports with elapsed milliseconds, and checks that both partner routes disappear after withdrawal. The [B configuration](../../../fixtures/captures/eos/rip-filters/window-b-config.json) and [C configuration](../../../fixtures/captures/eos/rip-filters/window-c-config.json) each have a digest in their respective observation record.

In each vector a `1` denotes presence. Import bits map to the two /25s in ascending order. Export bits map to the two /32s in ascending order. Both longer trials expected `01` in each direction. B returned `10` in all five route samples and both live advertisements. C returned `11` throughout. These are bounded observations from a virtual build. The cause and applicability to physical EOS remain open.

### Reversing the global permits

Run `bash lab/eos/run.sh rip-partner-d` in a fresh guest for [plan D](../campaign/rip-partner-d-v1.json).
The [six configuration groups](../../../fixtures/captures/eos/rip-filters/partner-d.json)
matched in the final snapshot. With both local routes connected and both partner
routes offered, the guest selected only the second /25. The peer saw only the
second /32 in two updates separated by at least five seconds. Withdrawal
restored the original table. This result shows that reversing the global
permits changes the exchange on this build. The interface-specific failures
in B and C remain open. There was no forwarding or IPv6 test.

## Static redistribution readbacks

Run `bash lab/eos/run.sh rip-static` from the repository root in the
development environment with no other lab active. This test creates two
internal Ethernet links without external connectivity. It uses the same
TUN device as the other routing trials. It sends the two [pinned
candidates](../../../fixtures/research/eos.json) sequentially with
a baseline check and scoped cleanup before continuing. No peer is started.

| Attempt | Result on cEOSarm-lab 4.35.8M |
| --- | --- |
| [1](../../../fixtures/captures/eos/rip-static/trial-1/observations.json) | Routing setup failed before any candidate command. The specific diagnostic was unavailable. |
| [2](../../../fixtures/captures/eos/rip-static/trial-2/observations.json) | The CLI reported the routing setup command unavailable even after six bounded retries. Both initial runs omitted the TUN device. |
| [3](../../../fixtures/captures/eos/rip-static/trial-3/observations.json) | With the routing device present, the /24 case retained every requested line and one unknown extra. The check stopped after cleanup. This record cannot identify the extra. |
| [4](../../../fixtures/captures/eos/rip-static/trial-4/observations.json) | Both checks observed all requested settings and one additional process shutdown. The test restored the initial global routing setting and verified removal of the policy before proceeding. |

The successful readback check recognizes only the exact additional
`router rip` → `shutdown` path. Other extra commands in the selected scopes
stop the trial. The [projected /24](../../../fixtures/captures/eos/rip-static/trial-4/selected-24.cfg)
and [projected /25](../../../fixtures/captures/eos/rip-static/trial-4/selected-25.cfg)
append the observed shutdown to that process. The placement inside the
section is reconstructed. Both model comparisons against the original
candidates report a difference. Keep the process disabled until actual
route exchange, filters and withdrawal can be tested in an isolated lab.

## Static export trial

Run `bash lab/eos/run.sh rip-export` with a fresh private
`ROSETTA_CACHE_DIR`. The runner requires a verified image and refuses to
reuse an existing lab container. It attaches an isolated peer to Ethernet1,
enables IPv4 routing if disabled, and applies the
[fixed policy](export/static-redistribution.cfg). Three installed discard
routes include a /24 and /25 permitted by exact matches and a third prefix
excluded by the implicit deny. The peer listens through shutdown, explicit
enablement and route removal. It checks the expected prefixes and metrics
only on version 2 responses from the pinned address and UDP port 520.
No traffic is forwarded.

The [results](../../../docs/rip.md#active-static-export-across-an-ethernet-handoff)
include an inconclusive first route-table check. Each trial records selected
lines under their original parents. The interface enable command may be
omitted from running configuration. The full and filtered RIB checks verify
the connected Ethernet route and installed static prefixes separately.
Cleanup removes the test configuration and the launcher removes the guest.
