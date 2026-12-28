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

## Fleet comparisons

Run `python tools/scale_fleet.py --copies 128` from the repository root with the project installed. The [batch checker](fleet.md) processes each of 1,024 synthetic device pairs in sequence. The generator uses a different hostname for every device and changes the observed hostname in 64 pairs, spread across all eight profiles. All other pairs retain the alternate native formatting.

The test verifies the row number, profile, comparison, issue code and result for every pair. It also requires the batch to fail when deliberate changes are present. The timer covers comparison, excluding input creation and cleanup. Temporary files are removed at the end. This measures repeated processing of eight configuration shapes. It cannot establish how often unseen production syntax will be supported.

## Larger local run

On revision `d2fcb87` with Python 3.12.8 on ARM64, the following checks passed.

| Command | Observed result |
|---|---|
| `python tools/scale.py --size 10000` | All 16 independent documents retained 10,000 entries each. The parser rejected all 16 mutations of the final entry. |
| `python tools/scale_fleet.py --copies 256` | Across eight profiles, 1,920 pairs compared equal and all 128 deliberate hostname changes were detected. No unexpected results in 2,048 pairs. |

These generated inputs repeat known patterns. A deployment review still needs sanitized full configurations, expected changes beyond hostnames and device-specific capacity measurements.
