# VyOS DHCPv4 relay and existing Option 82 information

A normal [DHCP exchange](../relayprobe/README.md) starts with an ordinary client. This test instead emulates a downstream relay at 192.0.2.2. Both Ethernet links and both endpoints live entirely inside one isolated VyOS guest. The sender uses UDP 67 and the receiving server listens at 198.51.100.2. No address is assigned to a client.

## Why the relay address matters

[The VyOS rolling guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) documents four modes for a request that already carries relay-agent information. [RFC 3046, sections 2.1 and 2.1.1](https://datatracker.ietf.org/doc/html/rfc3046#section-2.1) describes different treatment for an untrusted first hop and an already relayed request. A zero relay address can itself account for a drop. Every request here has the same nonzero downstream relay address and starts with one hop. The [ISC dhcrelay manual](https://kb.isc.org/docs/isc-dhcp-44-manual-pages-dhcrelay) explains the policy choices. The [VyOS service template](https://github.com/vyos/vyos-1x/blob/current/data/templates/dhcp-relay/dhcrelay.conf.j2) illustrates how the service uses those choices. That moving branch is background information only. The recorded image digest identifies the tested build.

## Test sequence

| Configuration | Requests without Option 82 expected at server | Requests with original Option 82 expected at server |
| --- | ---: | ---: |
| [Forward](forward.set) | 2 of 2 | 3 of 3 |
| [Discard](discard.set) | 2 of 2 | 0 of 3 |
| [Restore forward](forward.set) | 2 of 2 | 3 of 3 |

The first commit defines both interfaces, roles and the server. Subsequent commits change just the final policy command. Each readback must match the full intended state. Each phase sends one control packet, three packets carrying a Circuit ID and a second control. The server listens for seven seconds. It checks transaction identity, order, message type, client address, two relay hops and the unchanged relay address. Tagged requests must retain the exact Circuit ID bytes. An unexpected arrival, an altered option, duplicate, missing control or failed restore prevents a pass. The controls do not require the relay to add any particular option.

From the repository root, with all other network OS guests stopped, run `sh lab/vyos/run.sh relayguard`. The launcher uses the signed rolling ISO in a network-isolated container with one CPU and 3 GiB. QEMU is limited to one vCPU and 2 GiB. The password prompt is local and hidden. Only bounded results and reconstructed command quoting are exported under `.lab-cache/vyos-relayguard/`. No secrets, images, serial transcripts or packet contents belong in the public fixture set.

## Additional configuration coverage

The [research corpus](../../../fixtures/research/vyos.json) and [option tests](../../../tests/opennv/test_vyos_relay_options.py) distinguish forward, discard, append, replace and omission. They cover explicit defaults, hop limits 1 through 255, the packet-size setting from 64 through 1400 bytes and administrative disable with the service configuration retained. The current interface form separates listeners and upstreams. The parser rejects repeated scalar options, missing endpoints and combined deprecated and directional syntax.

The size limit governs insertion of agent information. It does not set the interface MTU. The offline cases leave enforcement of size and hop limits, administrative stop and start, append and replace behavior and module-specific forwarding open.

## Recorded attempts

[Trial 1](../../../fixtures/captures/vyos/relayguard/trial-1/trial.json) matched all three rows in the table on the 2026.12.24-0014 rolling ISO. Six of six controls arrived. The server saw three, zero and three marked requests respectively. The initial [forward](../../../fixtures/captures/vyos/relayguard/trial-1/forward/running-readback.set) and [restored](../../../fixtures/captures/vyos/relayguard/trial-1/restore/running-readback.set) readbacks were byte-identical. The [discard](../../../fixtures/captures/vyos/relayguard/trial-1/discard/running-readback.set) readback differed only in that value. All namespaces and the guest were removed.
