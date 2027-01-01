# RIPv2 between Arista EOS and SONiC FRR

For a point-to-point routing example with cost changes and a single host route withdrawal, see the [IS-IS lab](isis/).

Two independent routers exchange routes over one isolated Ethernet link. Each has two connected networks behind it. Only one route from each side should appear in its partner's table. The first test is whether the two companies' configurations match their written [agreement](../../docs/examples/extranet-eos-sonic/agreement.json).

| Side | Transit | Advertise | Keep local |
| --- | --- | --- | --- |
| Arista cEOSarm 4.35.8M, Ethernet1 | 192.0.2.101/30 | 198.51.100.1/32 | 198.51.100.2/32 |
| FRR 10.7.1 in SONiC VS master.1318746-cbd805516, Ethernet0 | 192.0.2.102/30 | 203.0.113.0/25 | 203.0.113.128/25 |

## Check the files offline

Run from a [development checkout](../../docs/project-guide.md#try-it-offline). No images are needed.

```sh
pair=docs/examples/extranet-eos-sonic
rosetta check-extranet "$pair/agreement.json" "$pair/eos.cfg" "$pair/config_db.json" \
  --right-frr "$pair/frr.conf"
python -m pytest -q tests/opennv/test_extranet_local_only.py tests/opennv/test_extranet_wire.py
```

The [agreement check](../../docs/ethernet-wan.md#keep-a-connected-network-private) compares both directions with the authorized prefixes. Replace the last filename with `lab/extranet/frr.cfg` to reproduce two warnings. One side expects more frequent updates and the passive LAN lacks a receive filter. A router that stops sending updates on a port can still accept them there. The [passive port trials](../sonic/rip/guard/README.md) test that risk separately.

## What happened on the wire

- [First attempt](../../fixtures/captures/extranet/trial-1/provenance.json) recorded four RIP packets from Arista and nine from FRR. FRR learned the permitted host route. Arista still lacked its partner's subnet after 40 seconds. Both configurations had matched their selected readbacks.
- [Second attempt](../../fixtures/captures/extranet/trial-2/observations.json) used the same device settings. The link finished seven pending UDP checksums on the FRR side. Both peers installed only the agreed routes. After the link went silent both learned routes disappeared within the 42.9 seconds it took to observe their absence. After reconnection both were present in the sample at 5.52 seconds. All six echo requests received replies. **The two policy warnings still apply.**
- [Third attempt](../../fixtures/captures/extranet/trial-3/observations.json) used matching timers and a deny-all import list on the passive FRR port. Both peers learned only the agreed prefixes. The first sample with both learned routes gone came after 41.29 seconds of silence. The first sample with both restored came after 3.76 seconds of reconnection. All six echo requests received replies. The [FRR readback](../../fixtures/captures/extranet/trial-3/frr.cfg) passed Rosetta's agreement check with the planned port settings.

The times include polling. They describe a single run. The routers' connected routes stay present during the interruption, so aging out a learned route is distinguishable from losing the underlying interface. We check a second route sample after sending traffic on each connection. Echo requests start at 203.0.113.1 and terminate on the Arista loopback. They verify reachability between endpoints. Transit forwarding, physical ports and production performance need separate tests.

## Repeat with both images

Prepare the pinned [EOS](../eos/README.md) and [SONiC VS](../sonic/README.md) images locally. Use a fresh private output directory. The guests together have a limit of 1.5 CPUs and 3.5 GiB of RAM. Both run with Docker networking disabled. The link uses their private test ports and two local pipes. Neither guest needs a published port or a host network interface.

```sh
export ROSETTA_CACHE_DIR="$(mktemp -d)"
bash lab/eos/run.sh extranet
```

For the policy warning case, use another fresh directory and `bash lab/eos/run.sh extranet-offset`. Both commands verify guest ownership and clean up their containers. The copy under `captures/extranet` includes a private session log. Keep it local. The archived test artifacts contain only fixed configuration fields, route projections, counts, timings and provenance.

The [Arista plan](../eos/campaign/rip-partner-a-v1.json) checks the six CLI groups against the running configuration. EOS normally omits interface enablement from this readback. We check active connected routes separately. The [SONiC guest](sonic_guest.py) creates Linux interfaces directly and starts the packaged FRR processes. It reads the routing configuration twice. The [CONFIG_DB example](../../docs/examples/extranet-eos-sonic/config_db.json) describes the same ports for offline checks. Automatic delivery from CONFIG_DB, service management and restart persistence remain open.

The [link](link.py) accepts only transit ARP, the specified echo pair and RIP v2 between these endpoints. Linux may defer a [transmit checksum](https://docs.kernel.org/networking/checksum-offloads.html) to the sending interface. The [packet socket](https://man7.org/linux/man-pages/man7/packet.7.html) reports pending checksums through auxiliary data. The pipe finishes only flagged RIP datagrams. The first attempt recorded no checksum metadata, so it cannot establish the exact cause of that failure.
