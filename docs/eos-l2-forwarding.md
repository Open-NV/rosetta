# EOS Layer 2 forwarding of MACsec frames

Rosetta models MACsec frame transit through EOS Ethernet ports and
subinterfaces. A forwarding profile controls which frames cross a handoff.
The separate [MACsec endpoint model](macsec.md) covers encryption, MKA
and key references.

The following profile binds a single Ethernet port.

```text
l2-protocol
   forwarding profile LAB-MACSEC-FWD
      macsec tagged forward
interface Ethernet1/1
   l2-protocol forwarding profile LAB-MACSEC-FWD
```

The single-profile API below stays compatible with earlier releases.
Multiple attachments use `profile-set`, with profiles keyed by `name`
and attachments keyed by `interface`. Every profile must be referenced.
A port has one binding and each protocol has one selector within a profile.
Each profile requires a MACsec rule. Its independent `companion-frame`
rules may select IS-IS, PAUSE, LACP, LLDP or STP.

The [ten research inputs](../fixtures/research/eos.json) with IDs starting
`eos-macsec-frame-transit-` distinguish documented and inferred forms.
The documentation shows a tagged MACsec rule, untagged PAUSE and an
unqualified IS-IS action. Its detail output shows both IS-IS columns active.
Rosetta uses the model value `all` for an unqualified action and emits
no literal `all` keyword. Applying this pattern to MACsec or other
protocols is a syntax assumption pending device checks. The manual shows
the parent prompt without spelling out the entry command. These cases use
`l2-protocol` as the global parent. Conflicting selectors, drop, trap and
unsupported forwarding rules fail closed.

The historical `eos-hw-macsec-l2-forwarding` fragment omits the global `l2-protocol` context that contains `forwarding profile`, and has an additional `exit` before the interface. It remains a negative fixture. The corrected examples are independent synthetic vectors from `tools/eos_forwarding_vectors.py` (`l2fwd-ethernet`, `l2fwd-subinterface`).

Arista's [EOS 4.37.1F Layer 2 Protocol Forwarding guide](https://www.arista.com/en/um-eos/eos-layer-2-protocol-forwarding) documents `macsec tagged forward`, Ethernet and subinterface profile attachment, and `show l2-protocol forwarding interface`. It also says a specific TCAM profile is required except for the narrow LACP-only Type-5 PW case. TCAM configuration and activation are deliberately outside this model. Validate the required system TCAM profile, platform support, TCAM consumption and traffic behavior separately before deployment. The config round trip verifies only declared syntax and references.

## Compare a saved detail table

On [cEOSarm-lab 4.35.8M](../lab/eos/l2_forwarding/README.md), the global `l2-protocol` command remained unavailable after a retry. The switch rejected the detail query. We built this [two-port configuration](../examples/eos-l2-transit.cfg) and [synthetic status table](../examples/eos-l2-transit-detail.txt) from the documented layout for testing offline.

```sh
.venv/bin/rosetta check-eos-l2-forwarding examples/eos-l2-transit.cfg examples/eos-l2-transit-detail.txt
```

For a real comparison, save the complete `show l2-protocol forwarding interface detail` table without the prompt or command echo. Supply the corresponding configuration with all its forwarding bindings. The reader requires the eight documented protocol columns, each split into tagged and untagged, and the forward-only action legend. Other layouts need separate review.

Rosetta checks the exact profile name per Ethernet port or subinterface, then compares the individual actions. The example expects tagged MACsec traffic on the first port and untagged MACsec traffic on the second. An extra untagged action on the first port yields `unexpected-macsec-untagged`. A missing row and a row on the wrong subinterface both prevent a match. The report leaves out all names and addresses.

Exit code 0 means the selected settings agree with the supplied table, 1 means they differ and 2 means the input could not be verified. A match leaves frame delivery, encryption and TCAM resources unverified.

## Physical qualification

Use the exact platform and ASIC mapping. The guide limits distinct profiles
to 31 across subinterfaces per FAP and includes front-panel ports in the
Type-2 count. Sharing depends on the FAP and core. A global device count
cannot enforce this limit. On Type-1 hardware check for incompatible IP,
IPv6 and MPLS subinterface PBR features. For IS-IS, verify the TCAM snoop
action. Rosetta leaves the TCAM dependency unresolved.

1. Check the active TCAM profile and allocation before touching a lab port.
2. Compare `show l2-protocol forwarding interface detail` on each selected
   port and a control port. Record tagged and untagged columns separately.
3. Send the selected and excluded frame types in both directions. Verify
   packet captures and counters on the intended egress and the control port.
4. Remove one binding and repeat on a remaining shared binding. Restore the
   original configuration and check resource use. Separately qualify the
   endpoint MKA session, encryption and replay behavior.

## API

```python
from opennv_rosetta.eos_l2_forwarding import Projection, render, validate
```

`Projection("eos").consume(statement)` consumes the scoped native statements, `data()` returns the typed projection, `validate(data)` checks the exact model, and `render("eos", data)` returns canonical native text.

This is the feature subtree. In the full device model the interface header belongs to the shared interface list.

```json
{
  "profile": "eos",
  "forwarding-profile": {
    "name": "LAB-MACSEC-FWD",
    "macsec-frame": {"tagging": "tagged", "action": "forward"}
  },
  "attachment": {"interface": "Ethernet1/1", "profile": "LAB-MACSEC-FWD"}
}
```
