# Offline scale checks

Run `python tools/scale.py --size 5000` from an installed development checkout.
The generator processes one synthetic document at a time. To isolate families,
repeat the case option, for example
`python tools/scale.py --case xr-peers --case sonic-routes --size 5000`.

| Profile | Generated data |
|---|---|
| Classic IOS | A standard BGP community list and a separate RIP passive-interface list |
| Autonomous IOS XE | Separate documents for BGP neighbors, IPv4 host routes, ordered prefix lists, classic EIGRP network statements, extended IPv4 ACL entries and per-interface RIP prefix filters |
| Controller-managed IOS XE | IPv4 host routes scoped to service VRF 25 |
| NX-OS, IOS XR | Nested BGP neighbor address families with distinct export policy references |
| EOS | IPv6 prefix-list submode with ordered host matches and IPv4 RIP network selectors |
| SONiC | CONFIG_DB static host routes and OSPFv2 network rows with composite keys |
| VyOS | IPv6 host routes with a documentation next hop |

Each case checks the typed row count. It compares every rendered statement
with the generated input in order, ignoring standalone CLI separators.
SONiC comparison checks the decoded JSON entries independently of object
ordering or whitespace. CI repeats a smaller batch with 512 entries per
document. A second test adds an unsupported final command or an unknown
field to the last CONFIG_DB entry and requires rejection.

The JSON output separates parsing from rendering and its validation pass.
Timings depend on the Python interpreter, CPU load, architecture and other
work on the host. Use the same environment when comparing revisions.
These tests measure offline configuration handling only. Device limits,
forwarding capacity, TCAM consumption, convergence and recovery require
measurements on the intended equipment.

The generator also injects one unsupported last statement or field in each full-size document. It reports success only when the strict parser rejects that change. The negative check is excluded from the positive timing measurements.

A run with 5,000 entries per document processes 80,000 entries across 16 independent documents. The RIP cases exercise parsing and order preservation. Their synthetic interface counts and externally named filters do not imply hardware capacity or a complete partner deployment.
