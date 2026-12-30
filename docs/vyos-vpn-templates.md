# VyOS VPN configuration on Ethernet handoffs

Rosetta models selected tunnel settings and external dependencies. The [synthetic rows](../fixtures/research/vyos.json) do not contain working credentials. They are offline review inputs. Never commit real private or shared keys, client profiles, certificate bundles or unredacted readbacks.

## WireGuard

The [VyOS guide](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html), [pinned interface definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_wireguard.xml.in) and [pinned verifier](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/interfaces_wireguard.py) inform the `vyos-wireguard` model. It preserves named interfaces, IPv4 and IPv6 addresses, port, MTU, description, disablement, VRF, firewall mark, DNS retry count, per-client threading and peer settings. Each peer has permitted networks, a public-key reference, optional preshared-key reference, optional keepalive and either a numeric endpoint or a DNS name with a port. A roaming peer may have neither an endpoint nor a port. Exact duplicate networks on one interface are rejected. Nested networks on different peers require review.

Use **synthetic reference templates only**. A private reference such as `${LAB_WG_EAST_PRIVATE_KEY}` names a placeholder in the fixture. The typed model stores the label, without the delimiters. Rendering returns quoted placeholders. No environment expansion or key lookup occurs. These labels are Rosetta conventions. The VyOS key validator requires actual material at deployment. The native syntax inspector retains original input, so redact before inspection.

The [paired checker](../opennv_rosetta/wireguard_pair.py) assumes one addressed tunnel, one peer and one directly connected Ethernet interface per device. It compares the label convention across both peers, the optional shared reference, permitted tunnel addresses, endpoint and listen ports and explicit tunnel MTUs. Each Ethernet interface has a working assumption of 1500 bytes unless configured otherwise. The checker reserves 80 bytes in both address families, following the conservative allowance in [Linux wg-quick](https://git.zx2c4.com/wireguard-tools/tree/src/wg-quick/linux.bash). Additional encapsulation and a smaller transit MTU require an independent budget. Key labels cannot authenticate a peer. Valid routed or translated paths can fail this direct-link check.

```python
from pathlib import Path
import json

from opennv_rosetta.wireguard_pair import check_wireguard_pair

cases = json.loads(Path("fixtures/research/vyos.json").read_text())
inputs = {c["id"]: c["native"] for c in cases}
for mode in ("v4-fixed", "v6-fixed", "v4-roaming"):
    prefix = f"vyos-wireguard-{mode}-"
    report = check_wireguard_pair(inputs[prefix + "east"], inputs[prefix + "west"])
    assert report.passed_pair_checks
    print(report.reviews)
```

[Regression tests](../tests/opennv/test_vyos_wireguard.py) also cover staged and disabled peers, a hostname endpoint, multiple peers, missing routing instances, default routes, attachment to a software flowtable, malformed references and redacted error reporting.

## OpenVPN

The [VyOS interface guide](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn.html), [site-to-site examples](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn-examples.html), [pinned XML](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/interfaces_openvpn.xml.in) and [configuration verifier](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/interfaces_openvpn.py) inform the `vyos-openvpn` model. It covers selected `vtunN` client, server and site-to-site fragments, TUN and TAP, UDP and TCP roles, pools, pushed routes, keepalive, MTU, TLS object names, synthetic fingerprints and cipher selection. The example set does not establish SSTP support.

[Tests](../tests/opennv/test_vyos_openvpn.py) check the native leaves, per-family pool limits, tunnel address families, invalid endpoint roles and cross-profile refusal. Missing or unsupported fields can keep a fragment from being a complete working configuration. Resolve PKI objects and policy separately. Raw private keys, passwords and arbitrary options are outside the projection. A syntactically accepted algorithm is never a recommendation.

## Standalone IPsec remote-access pools

The [VyOS pool guide](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/remoteaccess_ipsec.html#address-pools) defines prefix and explicit range allocation. Rosetta accepts either a prefix or both range endpoints, in either input order. It checks address families, rejects overlaps and preserves per-pool DNS servers. An isolated pool can be reviewed on its own. A pool alone does not establish a working connection.

## Live configuration results

The [two isolated VPN trials](../lab/vyos/vpn_policy/README.md) recorded WireGuard, OpenVPN and IPsec pool settings on rolling 2026.12.24-0014. On the tested OpenVPN server, an explicit passive role required a TLS authentication key reference. Rosetta retains the original input for review and reports the unsupported combination. See the [saved comparison](../tests/opennv/test_vyos_vpn_policy_observations.py) for positive and negative cases.

## Evidence still needed

Qualify both endpoint releases on an isolated Ethernet underlay with independently provisioned disposable identities. Verify authorization and route selection for allowed and denied prefixes in both directions, then test MTU, peer loss, recovery and persistence. Keep configuration readback, authentication, route installation and packet delivery as separate observations.
