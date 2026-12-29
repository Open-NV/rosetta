# EOS tagged MACsec L2 protocol forwarding

`opennv_rosetta.eos_l2_forwarding` models one EOS Layer 2 Protocol Forwarding profile with the documented `macsec tagged forward` rule and one Ethernet or Ethernet subinterface attachment. It forwards tagged MACsec protocol frames at Layer 2. It does not configure MACsec encryption, MKA, key material, or a MACsec endpoint.

The following profile binds a single Ethernet port.

```text
l2-protocol
   forwarding profile LAB-MACSEC-FWD
      macsec tagged forward
interface Ethernet1/1
   l2-protocol forwarding profile LAB-MACSEC-FWD
```

A subinterface attachment such as `Ethernet2/1.100` is also accepted. The model requires the attachment profile name to equal the sole declared profile name. Untagged/all modes, other forwarded protocols, extra profile options, multiple attachments, and unrelated nested statements are rejected.

The historical `eos-hw-macsec-l2-forwarding` fragment omits the global `l2-protocol` context that contains `forwarding profile`, and has an additional `exit` before the interface. It remains a negative fixture. The corrected examples are independent synthetic vectors from `tools/eos_forwarding_vectors.py` (`l2fwd-ethernet`, `l2fwd-subinterface`).

Arista's [EOS 4.37.1F Layer 2 Protocol Forwarding guide](https://www.arista.com/en/um-eos/eos-layer-2-protocol-forwarding) documents `macsec tagged forward`, Ethernet and subinterface profile attachment, and `show l2-protocol forwarding interface`. It also says a specific TCAM profile is required except for the narrow LACP-only Type-5 PW case. TCAM configuration and activation are deliberately outside this model. Validate the required system TCAM profile, platform support, TCAM consumption and traffic behavior separately before deployment. The config round trip verifies only declared syntax and references.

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
