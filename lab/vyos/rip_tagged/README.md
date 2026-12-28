# RIPv2 on VLAN 217

This separate trial changes the [untagged experiment](../rip/README.md) to use a VyOS Ethernet VIF and an isolated Linux VLAN interface. The [25 commands](candidate.set) keep the existing local and partner prefix controls. See [VyOS Ethernet interfaces](https://docs.vyos.io/en/1.5/configuration/interfaces/ethernet.html) and [RIP interface settings](https://docs.vyos.io/en/rolling/configuration/protocols/rip.html).

Run the following from the checkout with the [VyOS prerequisites](../README.md) and the single lab slot free.

~~~sh
bash lab/vyos/run.sh rip-tagged
~~~

The deterministic archive includes the tagged guest and peer and the two untagged modules they reuse. The archive digest, guest startup markers and exact configuration must match. The console event format and isolated QEMU hubs are shared with the untagged trial. The archive, candidate digest and evidence schema distinguish the cases.

VyOS uses eth0.217 with 192.0.2.1/30. The peer uses eth1.217 with 192.0.2.2/30. The guest verifies the VLAN ID and parent before moving the peer interface to a separate network namespace. The peer checks its address and VLAN ID there before sending updates. The router must learn the permitted route through eth0.217 and remove it after the peer advertises metric 16. A response containing an unexpected prefix fails the trial. The guest is discarded after the checks.

This experiment measures one software link. Testing tagged frames on a physical handoff, untagged or wrong-tag rejection, forwarding through the router, authentication and a separate vendor peer requires additional evidence. The [Cisco and VyOS configurations](../../../docs/examples/extranet-vyos-tagged/) are a separate offline comparison.

## Signed ISO result

[Trial 1](../../../fixtures/captures/vyos/rip-tagged/trial-1/) on VyOS rolling 2026.12.24-0014 matched all 25 settings. The peer announced the permitted route and a second, excluded route. The guest learned the permitted route on eth0.217, the excluded route was absent from the samples and the permitted route was removed on withdrawal. The peer received the intended export. Each statement in the public readback was reconstructed only after matching the guest's returned fields. The archive digest binds this result to the four files used in that trial.
