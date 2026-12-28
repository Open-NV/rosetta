# VyOS IPsec site-to-site and group configuration

Rosetta models a bounded non-secret subset of VyOS IPsec. It includes IKE and
ESP groups with selected proposal fields, X.509 peer references, policy-based
selectors, VTI bindings and VTI interface addresses. The model never accepts
PSK secrets, private-key material, passphrases, or RSA private-key settings.
Certificate and CA-certificate values are object names only. Their existence,
contents, trust, and private-key association are not verified here.

Policy-based peer configuration uses numbered local and remote prefixes. A
route-based peer binds a VTI and should disable route autoinstall. The docs
describe routing to remote networks through that VTI as a separate step. The
typed subset prevents a peer from mixing these two forms. Device checks report
missing group or VTI references, certificate reference uncertainty, and review
flags for peer compatibility and route behavior. Those checks do not establish
reachability or negotiation.

## Isolated guest test

The [Ethernet candidate](../lab/vyos/ipsec/candidate.set) committed on VyOS
rolling 2026.12.24-0014. All 13 statements matched the [sanitized readback](../fixtures/captures/vyos/ipsec/running-readback.set),
including 11 statements for the named IKEv2 and ESP groups. The [run record](../fixtures/captures/vyos/ipsec/provenance.json)
identifies the signed ISO and resource limits. There was no remote peer or
authentication material. This test covers configuration acceptance only.

## References

- [VyOS IPsec site-to-site](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/site2site_ipsec.html)
- [VyOS VTI](https://docs.vyos.io/en/rolling/configuration/interfaces/vti.html)
