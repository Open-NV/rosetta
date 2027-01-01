# SONiC routing changes with Ethernet still up

Run these commands from the repository root in the
[development environment](../../../../docs/project-guide.md#try-it-offline).
The first command checks the committed reports offline. The second starts
three isolated guests using the [cached SONiC VS image](../../README.md).
It needs a new output directory.

```sh
python -m lab.sonic.split.link.run --replay fixtures/captures/sonic/split/link
python -m lab.sonic.split.link.run "$(mktemp -d)/result"
```

Each routing guest runs two directly started FRR 10.7.1 endpoints in
separate network namespaces connected by an Ethernet pair. The syntax
guest runs only `vtysh -C -f`. The three guests use separate container names,
a combined maximum of 1.5 CPUs and 1.5 GiB of memory, read-only images and
no external links. Each owner removes its own guest.

## Changes and results

| Trial | Change on the blue endpoint | What both endpoints saw |
| --- | --- | --- |
| [OSPFv3](../../../../fixtures/captures/sonic/split/link/ospf6.json) | [Hello interval 3](ospf6-hello.cfg) with 2 on red, then restore 2. [Dead interval 9](ospf6-dead.cfg) with 8 on red, then restore 8. | Each mismatch lost Full adjacency and the remote IPv6 loopback route. Three connected stages delivered 18 echo replies. |
| [Level 2 IS-IS](../../../../fixtures/captures/sonic/split/link/isis.json) | Use a [different area](isis-different-area.cfg), then a [shorter hello interval](isis-shorter-hello.cfg). Make the [Ethernet port passive](isis-passive.cfg), then restore it. | Different areas and hello intervals worked. Passive mode withdrew four remote host routes. Three connected stages delivered 36 IPv4 and IPv6 replies. |
| [Interface syntax](../../../../fixtures/captures/sonic/split/link/interfaces.json) | Load [24 files](interfaces.json) containing VLANs, PortChannels and Ethernet or aggregate subinterfaces. | Each file passed the FRR syntax check. This experiment created no corresponding interface. |

The [probe](guest.py) uses the [earlier topology](../interior/guest.py).
It checks each stage's running configuration, neighbor state, selected
route, kernel route and carrier on both ends. For connected endpoints it
sends three echo requests in each direction per address family. For
disconnected endpoints it verifies that the system returns an unreachable
route lookup. These are endpoint checks. Transit forwarding and recovery
time under load need additional tests.

The reload can print a note that there was nothing to commit. The probe
records the note and requires the expected readback and traffic result
afterward. It rejects unrecognized messages. The original three-second
IS-IS hello setting disappeared from the running text and the one-second
setting appeared. FRR also expanded the LSP timers. The reports preserve
both the scoped display and the original [input references](run.py).
A new software version that displays these values differently requires
review.

The [offline checker](../../../../docs/frr-split.md#check-both-ends-of-a-link)
compares each pair twice using the requested files and the captured settings.
Neither test establishes that a switch starts these daemons or owns these
files at boot.
