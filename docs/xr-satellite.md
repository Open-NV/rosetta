# ASR 9000 host with 8011 satellite Ethernet ports

The [nV guide for ASR 9000](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=19)
documents the 8011-4G24Y4H-I and 8011-32Y8L2H2FH as satellite port extenders
from IOS XR 26.2.1. This inventory entry covers remote Ethernet ports
owned by that host. Check for a supported fifth-generation high-density
Ethernet line card. The [Nexus FEX](nxos-fex.md) and
[Catalyst Instant Access](ios-instant-access.md) models have separate
commands and hardware requirements.

**Hardware only.** The [release restrictions](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=57)
exclude MACsec on these satellites in 26.2.1. They also exclude satellite
breakout and warn of traffic interruption during dual-host switchover.
Do not infer support on the remote port from a successful test of a local
port, the presence of YANG paths or the behavior of a later release.

## Host settings

The [three hardware fixtures](../fixtures/hardware/iosxr.json) use synthetic
identities and a subset of the host hierarchy in Cisco's
[configuration example](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=80). The example
also contains timing settings. Those settings are outside this projection.
These fragments assume discovery, addressing, compatible images, optics
and required port modes are already arranged in the isolated lab.

| Fixture suffix after `iosxr-asr9k-nv-8011-` | Satellite | Host link | Selected remote port |
| --- | --- | --- | --- |
| `4g24y` | 100, 8011-4G24Y4H-I | HundredGigE0/0/0/4 | TenGigE 0/0/6 |
| `32y` | 200, 8011-32Y8L2H2FH | HundredGigE0/0/0/0 | TenGigE 0/0/18 |
| `dual` | Both satellites on a single host | Both links | One per satellite |

The [projection](../opennv_rosetta/xr_satellite.py) connects each
`xr-satellite/satellite` entry to a `fabric-link` by a YANG leafref. It
requires a unique [ID and serial number](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=68)
and one physical host link per declared satellite in this subset. Serial
numbers are used for satellite authentication. Keep the real ones private.
A reused port number on a different satellite refers to a different port.
Multiple fabric links per satellite, ranges, timing offload, port-mode changes,
discovery policy and dual-host controls require separate modeling.

The [physical interface naming table](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/hardware/hig-fixed-8010/b-8010-series-routers-hig.pdf#page=29)
gives TenGigE indices 4–27 on the 4G24Y and 4–43 on the 32Y. The
`remote-ports` operand drops the local chassis component. The model checks
these numbering limits. Eligibility still depends on the exact
[port mode](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/nV/command/reference/b-nv-cr-asr9k/b-nV-cr-asr9k_chapter_01.html). For instance, on the 32Y,
`4x100-32x10` allows 10G ports 12–43, while `3x100-40x10` allows
4–43. Neither a valid index nor an initial discovery port proves that
an access port is usable for the requested speed. Because this projection
does not model satellite-side port mode, `check_device` adds
`xr-satellite-32y-ports-4-11-require-3x100-40x10-review-required` when a
32Y binding uses port 4–11. Confirm that the satellite is actually configured
for `3x100-40x10` before using those ports. Ports 12–43 do not receive that
additional mode-specific issue; the general hardware review still applies.

## Qualification

Run `python -m pytest -q tests/opennv/test_xr_satellite.py` offline.
The [tests](../tests/opennv/test_xr_satellite.py) compare the parsed
relationships, both statement orders and changed remote-port ownership.
They reject orphaned links, duplicate identities, noncanonical numbers,
mixed routed or bundle roles and cross-profile translations.

In a disconnected rack, confirm host, line card, satellite PIDs and XR
versions. Save a rollback point. Reconcile the actual identities and port
modes against the proposed bindings, then check the candidate before
commit. Compare `show running-config nv`, the individual host interface
sections and [satellite status](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/26xx/nv-systems/configuration/guide/b-nv-system-cg-asr9000-26xx.pdf#page=103)
with the intended associations. Test one traffic flow per selected remote
port and a control port on the other satellite. Interrupt one lab fabric
link, record which ports lose service and check recovery after restoration.
Restore the baseline and check the control again. Retain sanitized records
of the actual tests separately from these synthetic configurations.
