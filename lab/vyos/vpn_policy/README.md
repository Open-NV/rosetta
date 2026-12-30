# VyOS VPN settings on an isolated router

Two separate boots used the signed rolling image 2026.12.24-0014. Each ran alone on one CPU with two guest-only Ethernet ports. Each container was removed before any further boot. No external peer connected.

## What changed

The [earlier access attempt](../commit_review/README.md#separate-access-review) had no WireGuard key or OpenVPN certificates. The first new guest generated temporary credentials and checked the saved public settings after each change. [Eight of nine selections matched](../../../fixtures/captures/vyos/vpn-policy/trial-1/provenance.json). The guest completed but the host marked the run partial. Adding an explicit OpenVPN role produced an incomplete selection. The first probe could not identify the missing lines.

| Case | Observations from the first guest |
|---|---|
| WireGuard | [wg23](../../../fixtures/captures/vyos/vpn-policy/trial-1/wg.set) retained its address and disabled state. The [peer edit](../../../fixtures/captures/vyos/vpn-policy/trial-1/peer.set) added a listening port and two allowed prefixes. No tunnel handshake or traffic was attempted. |
| OpenVPN | The [server](../../../fixtures/captures/vyos/vpn-policy/trial-1/open.set) retained seven public settings with the certificate references. A [later edit](../../../fixtures/captures/vyos/vpn-policy/trial-1/push.set) retained a pushed route and an eight-client limit. |
| IPsec remote access | Separate [IPv4](../../../fixtures/captures/vyos/vpn-policy/trial-1/prefix4.set) and [IPv6](../../../fixtures/captures/vyos/vpn-policy/trial-1/prefix6.set) prefix pools retained DNS settings. [IPv4](../../../fixtures/captures/vyos/vpn-policy/trial-1/range4.set) and [IPv6](../../../fixtures/captures/vyos/vpn-policy/trial-1/range6.set) ranges retained both endpoints. No connection or address assignment was tested. |

## Why the OpenVPN role matters

The [second guest](../../../fixtures/captures/vyos/vpn-policy/trial-2/provenance.json) isolated this one difference. It began with the same [seven public settings](../../../fixtures/captures/vyos/vpn-policy/trial-2/open.set). The router rejected adding `tls role passive` to that certificate-based server without a TLS authentication key. A separate query showed [the original settings](../../../fixtures/captures/vyos/vpn-policy/trial-2/role.set) were unchanged. When the test included a temporary control-channel authentication key, the router returned [both the role and the key reference](../../../fixtures/captures/vyos/vpn-policy/trial-2/withauth.set). Removing both options and the temporary shared key [restored the starting selection](../../../fixtures/captures/vyos/vpn-policy/trial-2/restored.set).

Rosetta flags the client or server combination without an authentication key during device review. The server case was observed directly. The client warning follows the [VyOS configuration check](https://github.com/vyos/vyos-1x/blob/current/src/conf_mode/interfaces_openvpn.py). Check the target release before changing a deployed tunnel. No client, site-to-site tunnel or SSTP session was tested here.

## What is stored

The [guest](probe.py) supplies credentials through a private in-guest pipe. Its serial output contains fixed stage names, outcomes, public command indexes and quote positions. The [decoder](report.py) reconstructs only the selected public commands in observed order. Unrecognized values fail selection. The files omit WireGuard keys and all PKI material. The values `lab-ca`, `lab-server-cert` and `lab-control` identify references. The [offline tests](../../../tests/opennv/test_vyos_vpn_policy_observations.py) explicitly supply synthetic WireGuard reference slots for model comparison. The router never supplied these placeholders.

Use the [VyOS WireGuard guide](https://docs.vyos.io/en/rolling/configuration/interfaces/wireguard.html), [remote-access pool reference](https://docs.vyos.io/en/rolling/configuration/vpn/ipsec/remoteaccess_ipsec.html#address-pools), [OpenVPN examples](https://docs.vyos.io/en/rolling/configuration/interfaces/openvpn-examples.html) and [VyOS OpenVPN CLI tests](https://github.com/vyos/vyos-1x/blob/current/smoketest/scripts/cli/test_interfaces_openvpn.py) alongside the captured version. The examples and configuration checks do not establish client authentication, tunnel traffic, address leases, route installation, persistence or secure failover.

## Reproduction

Run this comparison from the repository root without Docker.

```sh
python -m pytest -q tests/opennv/test_vyos_vpn_policy.py tests/opennv/test_vyos_vpn_policy_observations.py tests/opennv/test_vyos_remote_pool_range.py
```

To gather new evidence, follow the [lab prerequisites](../README.md). Run `sh lab/vyos/run.sh vpn-policy` for the combined matrix or `sh lab/vyos/run.sh vpn-role` for the focused role test. Use a fresh guest for each and confirm teardown between runs. The first capture records the earlier probe revision. Its incomplete result remains in the history even though the focused test explained the restriction.
