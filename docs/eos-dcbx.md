# Check Arista storage traffic priorities

Rosetta reads and writes Arista EOS Data Center Bridging Exchange (DCBX) settings.
It can tell whether an iSCSI priority applies to both transport ports and flag
a disabled discovery protocol. **Check the peer before assuming traffic is
lossless.** Our virtual switch advertised the requested application priorities
but advertised no enabled priority for pause.

## Read a switch configuration

The [sample input](../examples/eos-iscsi.cfg) announces priority 5 for both
iSCSI ports. It explicitly enables LLDP in both directions on one physical port.

```text
lldp run
dcbx application iscsi priority 5
interface Ethernet1
 lldp transmit
 lldp receive
 dcbx mode ieee
!
```

```sh
rosetta parse eos examples/eos-iscsi.cfg > iscsi.json
rosetta translate eos iscsi.json
```

The [full result](../examples/eos-iscsi.json) uses the
[OpenNV YANG model](../opennv_rosetta/yang/opennv-rosetta.yang).
The `eos-dcbx` section preserves the shorthand. The regular system and interface
sections carry the LLDP settings. Rosetta keeps this extension specific to EOS.

```json
{
  "profile": "eos",
  "iscsi-priority": 5,
  "interface": [{"name": "Ethernet1", "mode": "ieee"}]
}
```

For different priorities on each port, substitute these lines for the shorthand.

```text
dcbx application tcp-sctp 860 priority 3
dcbx application tcp-sctp 3260 priority 4
```

Each command becomes a separate `dcbx-application` entry keyed by selector and
protocol ID. [Device comparison](device-check.md) treats the shorthand and
two matching TCP/SCTP entries as equivalent. It still detects a missing port,
a different selector or a changed priority. A saved file containing both the
shorthand and an overlapping TCP/SCTP entry is ambiguous and is rejected.

## What the model covers

| Setting | Supported forms |
|---|---|
| Application priority | iSCSI, EtherType 1536–65535, or a port 1–65535 with `tcp-sctp`, `udp` or `tcp-sctp-udp`. Priority 0–7. |
| Enhanced Transmission Selection (ETS) | Map a class of service 0–7 to a traffic class 0–7. Assign a bandwidth percentage 0–100 per traffic class. |
| Physical Ethernet port | IEEE, CEE or explicit `none` mode. [Priority flow control](pfc.md) and [LLDP](lldp.md) share the same port section. |

The [Arista configuration guide](https://www.arista.com/en/um-eos/eos-dcbx-and-flow-control)
documents these commands and the LLDP dependency. The [device check](device-check.md)
flags explicit LLDP disables on active DCBX ports, a global disable and ETS
allocations above 100%. A missing setting can depend on a platform default.
A matching comparison still requires review of queue mapping and the other end.

The [hardware examples](../fixtures/hardware/eos.json) include iSCSI with
priority flow control and separate EtherType selectors for FCoE and its
initialization protocol. [RFC 8519](https://www.rfc-editor.org/rfc/rfc8519.html)
identifies their decimal values as 35078 and 35092. These settings advertise
priorities. They do not configure FCoE switching, VSANs, virtual Fibre Channel
ports, FIP snooping or zoning. Those capabilities remain unverified on EOS.

## What reached the peer

In the [seven-step cEOS test](../lab/eos/dcbx/README.md), a private Ethernet
peer saw 16 LLDP advertisements. All three frames after the shorthand change
included ports 860 and 3260 at priority 5. After separate assignments, both
ports appeared with their own priorities. Turning DCBX off left ordinary
LLDP visible. Clearing the application table and re-enabling IEEE mode
produced frames without the earlier assignments.

**The priority 3 pause request did not appear in the selected configuration
or in the IEEE enable bitmap.** Verify the local and peer application tables,
PFC counters, buffer headroom and packet loss under controlled load on the
intended hardware. Neither a successful CLI response nor a priority
advertisement establishes working pause behavior.
