# Routing trial on cEOSarm-lab 4.35.8M

The original [no-dataplane-interface trial](../bgp-unavailable.txt) could not enter BGP configuration. A [published virtual EOS report](https://blog.ipspace.net/2025/09/eos-no-interfaces/) suggested investigating dataplane interface discovery. We supplied two isolated veth pairs, verified Ethernet1 was present, entered configuration mode, and set a synthetic hostname. The guest [reported ip routing unavailable](initial-rejection.txt) seven times at 15-second intervals. The session never reached the BGP command.

The container had a private cgroup namespace, no external network, one CPU and a 3 GiB memory cap. The Ira agent failed during network parameter setup, and Etba reported a missing file. The container had a read-only /proc/sys mount and no TUN character device. These observations alone cannot establish causation or hardware support. The container was removed. No raw process dumps or unfiltered console output are included.

## Successful follow-up

A fresh isolated guest on the same build also received the TUN character device for local TAP interfaces and writable IPv4/IPv6 sysctls in its own network namespace. The enclosing /proc/sys remained read-only. There were no external network attachments. Ira, Etba and IpRib were running. The CLI first reported routing unavailable, then accepted it on the next attempt 15 seconds later.

The [command stream](candidate.txt) records successful input after entering global configuration. [Rosetta input](candidate.cfg) adds indentation to the identical stream. The [readback](running-readback.cfg) contains exactly the 16 selected lines from the running configuration in their observed order and indentation. EOS reversed the interface order and placed ip routing after the interface definitions. Tests compare interfaces by name, preserve the BGP address family and match each setting to its original parent. The explicit router ID is the Ethernet1 address. Loopback101 is a separate test address.

This is a same-session configuration observation. No peer process ran, no route exchange or packet delivery was measured, and no startup configuration was saved. The container was removed.
