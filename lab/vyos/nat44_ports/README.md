# Check NAT exclusions at TCP and UDP port boundaries

From the repository root, run `./lab/vyos/run.sh nat44-ports` using the [VyOS lab setup](../README.md). For quick checks without a guest, follow [Check VyOS NAT rules](../../../docs/nat44.md#check-vyos-nat-rules).

The lab uses one disposable VyOS live ISO with two isolated Ethernet segments. A client namespace on the inside and a server namespace on the outside swap roles for the inbound test. The WAN peer owns 203.0.113.9 on its interface. A static route via 198.51.100.2 reaches that address. No traffic uses the host network.

The [candidate](../../../examples/vyos-partner-nat.set) supplies a broad masquerade rule before an exclusion with a lower rule number. The exclusion requires all four conditions.

- The source is within 192.0.2.0/25.
- The destination is within 203.0.113.0/24.
- The TCP or UDP source port is 40000 through 40002, or 40500.
- The destination port is 443 or 8443.

The [first ten cases](../../../examples/vyos-partner-nat-flows.json) have a live endpoint. On each exchange, the client binds its specified source address and port. The server checks the source address it receives and its local endpoint. Both sides verify the application message. Only a completed request and reply earn a passing result. The outside client also connects to TCP 8443 to check that the disabled destination rule 90 leaves rule 210 active. The eleventh case checks a missing port mapping offline. There is no live listener for that case.

The [guest archive](bundle.py) includes the fixed [test](probe.py) and [shared network helpers](../nat44/probe.py). The guest returns only the matching quote positions for committed configuration statements and a sequence of completed flow IDs. The host checks the archive digest and reconstructs the selected commands in candidate order. The result records only the verified endpoints and transport for each completed exchange. It does not claim that the router reported a particular rule number or that a firewall policy permits other traffic.

## Observed result

VyOS rolling 2026.12.24-0014 returned all [26 selected statements](../../../fixtures/captures/vyos/nat44-ports/running-readback.set) and completed [seven TCP and three UDP exchanges](../../../fixtures/captures/vyos/nat44-ports/trial-1.json). The table follows the case order in the saved packet file.

| Cases | Observed result |
|---|---|
| 1 through 5 | Source ports 39999 and 40003 used the WAN address. Ports 40000, 40001 and 40002 kept the client address. |
| 6 and 7 | The same source port 40500 kept its address on the way to port 8443 and used the WAN address for port 8444. |
| 8 and 9 | A different client subnet or destination outside the exemption selected masquerade. |
| 10 | An inbound request to TCP 8443 reached 192.0.2.2 on 2443, bypassing the disabled redirect to 192.0.2.4. |

Two namespaces shared one kernel. This trial does not measure failover, offload, session capacity or survival after reboot.
