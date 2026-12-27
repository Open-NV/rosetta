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
