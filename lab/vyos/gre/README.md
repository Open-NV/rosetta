# VyOS IPv4 GRE verification

Run `./lab/vyos/run.sh gre` after [preparing the lab](../README.md).
The [five statements](candidate.set) use the
[VyOS tunnel interface syntax](https://docs.vyos.io/en/rolling/configuration/interfaces/tunnel.html).
The test checks their native paths, typed round trip and input hash before
accepting evidence. The signed ISO boots with one vCPU and two guest-only
virtio interfaces on a private QEMU hub. Docker networking is disabled.

| Endpoint | Port and outer address | Tunnel and inner address |
|---|---|---|
| VyOS | eth0, 192.0.2.1/24 | tun10, 198.51.100.1/30 |
| Linux in a guest network namespace | eth1, 192.0.2.2/24 | gre-peer, 198.51.100.2/30 |

The probe reads the boot configuration and rejects existing target settings
except bare Ethernet ports and their expected hardware identifiers. After
commit it checks every target statement. Only the quote locations on the
known input tokens cross the serial connection. The host reconstructs the
five matching commands in candidate order. A failed packet check can retain
a separately verified readback.

Both directions must deliver three out of three echo replies. Each endpoint
must transmit and receive at least six GRE packets across the two exchanges.
The checker requires per-interface counters and successful cleanup.
The Linux peer shares the guest kernel. This experiment leaves independent
implementation interoperability, IPv6, fragmentation, path MTU discovery,
failover and physical forwarding open.

## Captured trial 1

On 2026-12-27, the signed 2026.12.24-0014 rolling image committed the
[five inputs](../../../fixtures/captures/vyos/gre/candidate.set).
[Readback](../../../fixtures/captures/vyos/gre/running-readback.set)
matched all five after normalizing the CLI quotes.
[The measured run](../../../fixtures/captures/vyos/gre/trial-1.json)
returned 3/3 replies from each direction. VyOS sent six GRE packets and
received seven. The Linux peer received six and sent seven. The counter
deltas include all tunnel packets during the measurement interval. The
extra packet was not classified. The guest was removed after the run.
