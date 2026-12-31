# Isolated IPv6 unicast BGP prefix-policy campaign

Run `bash lab/eos/run.sh ipv6-policy` from the repository. The wrapper
`bash lab/eos/ipv6/run.sh` is equivalent. Use the existing verified local
cEOSarm image and temporary guest. The same owned-container boundary cleans
up the fresh guest when the campaign exits. Docker uses `--network none`,
one CPU, and a 3 GiB memory limit. The Python speaker runs inside its own
guest network namespace. Its only peer link is the isolated veth connecting
it directly to EOS.

The experiment uses the documentation range `2001:db8::/32` and ASNs
64512 and 64513. Both BGP transport endpoints are IPv6. The two router IDs
are IPv4-form identifiers from RFC 5737 documentation space.

| Role | Permitted | Rejected |
| --- | --- | --- |
| Peer to EOS | `2001:db8:110::/64` | `2001:db8:111::/64` |
| EOS to peer | `2001:db8:210::/64` | `2001:db8:211::/64` |

The speaker and EOS must negotiate IPv6 unicast (AFI 2, SAFI 1) during
OPEN/KEEPALIVE establishment. The speaker sends both incoming prefixes
with MP_REACH_NLRI. The EOS default BGP table must select the permitted
prefix via `2001:db8:1::2` and contain no entry for the rejected prefix.
Both locally originated networks must be selected in the same BGP table.
The peer checks the permitted EOS export and rejects any other observed
advertisement, including a transient advertisement of the denied network.

The speaker next sends MP_UNREACH_NLRI for both incoming prefixes. The EOS
BGP table must show both prefixes absent with the local networks still
selected. The campaign enters EOS IPv6 address-family configuration mode
and waits for the peer to confirm it still holds exactly the permitted
export before submitting the command to remove that network statement.
The peer rejects every nonempty withdrawal before this checkpoint. After
the checkpoint, it must receive an explicit MP_UNREACH_NLRI containing
only the permitted EOS prefix, with no re-advertisement. An end-of-RIB
marker with empty MP_UNREACH_NLRI is treated as zero withdrawn prefixes.
The final BGP table must show the permitted export absent while the denied
local network remains selected. The peer session stays connected during
these checks. The actual IPv6 BGP table is queried at each stage.

The capture directory is `$ROSETTA_CACHE_DIR/captures/ipv6-policy` (the same
external cache convention as the EOS lab). The files are:

- `candidate.txt` and `withdraw-candidate.txt` contain the exact submitted
  synthetic commands, including the mode transitions.
- `verified-lines.txt` is a sorted set of exact synthetic matches from the
  initial running configuration. The sorting removes CLI context.
- `readback.json` contains the bounded peer milestones and per-prefix
  facts from the three observed BGP tables. Raw CLI output and arbitrary
  guest diagnostics are discarded.

Run the offline candidate and protocol tests with
`python -m pytest tests/opennv/test_eos_ipv6_peer_policy.py`. To replay the
sanitized capture, use
`python lab/eos/ipv6/validate_capture.py CAPTURE_DIR`. The validator replays
Rosetta parsing and EOS rendering of the submitted candidate, checks that
the IPv6 policy references resolve and verifies direction and address-family
scope. The offline tests
include malformed UPDATEs, absent capabilities, wrong peer identity and
next hop, denied or leaked routes, missing withdrawal, and corrupted
evidence. The campaign examines IPv6 unicast BGP control-plane route
selection on this guest and the isolated peer. Its scope excludes packet
forwarding, hardware behavior, Internet routes, policy scale, additional
address families, and timing guarantees.

## References

- Arista EOS [ACLs and Route Maps](https://www.arista.com/en/um-eos/eos-acls-and-route-maps) describes IPv6 prefix-list submode and route-map matching.
- Arista EOS [Border Gateway Protocol (BGP)](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) describes per-address-family activation, neighbor route maps, and IPv6 BGP table commands.
- [RFC 4760](https://www.rfc-editor.org/rfc/rfc4760.html) specifies the multiprotocol capability and MP_REACH_NLRI / MP_UNREACH_NLRI path attributes.
- [RFC 2545](https://www.rfc-editor.org/rfc/rfc2545.html) specifies the IPv6 next-hop encoding.


## Evidence versions

Schema version 1 captures the original successful route exchange and
explicit withdrawal observations. Schema version 2 strengthens the
withdrawal test with a pre-removal peer checkpoint, rejects any earlier
nonempty withdrawal, and requires the exact observed withdrawal set after
that checkpoint. The validator supports both schema versions. The
preserved version 1 capture does not imply version 2's additional checks.

## Translated IPv6 filters across a restart

[View the four trials and packet counts](../../../docs/openconfig-bgp-filters.md#ipv6-filters-across-a-restart).

Use the [cEOS lab prerequisites](../README.md) and run this from the repository root with Rosetta installed in the active Python environment. Let the previous network OS exit first.

```sh
bash lab/eos/run.sh ipv6-filter-restart
```

The [runner](restart.py) converts [an IOS XE neighbor and its filters](../../../examples/iosxe-bgp-ipv6-filters.cfg) through OpenConfig. It checks the rendered commands against the approved translation before sending them to the isolated switch. The lab adds the Ethernet links, two local routes and their BGP advertisements. It saves the running configuration once, before the first exchange.

- Ethernet1 connects EOS to the IPv6 peer above. Ethernet2 connects it to a separate sender at `2001:db8:2::2`. Both endpoints live inside the guest in separate network namespaces.
- The [sender](datagrams.py) sends eight numbered UDP packets per destination. The receiver checks source, payload, destination, duplicates and the IPv6 hop limit. The limit must decrease from 42 to 41. Three earlier packets warm up the directly connected path and do not count toward delivery.
- The runner first checks UDP delivery to the connected destination with the virtual sender's original settings. It then turns off transmit checksum offload on `labacl0` inside the sender namespace, reads the setting back and repeats the check. The receiver records its UDP checksum error count for each interval. Neither the host nor the switch ports need an offload change.
- The connected destination `2001:db8:1::2` must receive all eight packets. The learned destination `2001:db8:110::7` should receive eight while its route is present and none after withdrawal. The filtered destination `2001:db8:111::7` should receive none in either phase.
- After withdrawing the partner routes, the runner removes one EOS advertisement without saving. It checks both the running and startup configurations and restarts the same container. Before reconnecting, it verifies that the saved advertisement and filters have returned. It creates fresh endpoints and repeats the exchange.

The external cache under `captures/ipv6-filter-restart/` holds the submitted commands, filtered configurations, boot times, peer observations and packet counts. Keep the session log private. A completed exchange alone cannot establish packet delivery. Check the control counts and the exit status.
