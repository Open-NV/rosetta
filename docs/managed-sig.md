# Secure internet gateways on managed IOS XE

Rosetta can read and write IPv4 routes to a secure internet gateway (SIG) and the active and backup tunnel choices on a managed Cisco edge. It can also compare a Controller data policy with the site and VPNs declared on one edge. Both checks run offline.

## Check a branch against its policy

The [sample branch](../fixtures/devices/managed/regional-sig.cfg) has site ID 140. Its LAN uses VPN 40. The [Controller policy](../fixtures/controller/regional-sig.cfg) selects sites 100 through 199 and site 301. It sends matching traffic from VPN 40 to a SIG and drops unmatched packets.

```sh
rosetta audit-controller fixtures/controller/regional-sig.cfg \
  --data-edge fixtures/devices/managed/regional-sig.cfg
```

The report shows one matching site attachment and one matching VPN. It flags that a service route and a policy both select a SIG in that VPN. This matters when the primary path or every tunnel fails. The check compares membership. It does not predict which packets will match a sequence or whether two destination prefixes overlap.

Change a local copy of the branch to site 200 to see an attachment warning. In a fresh copy, change the policy VPN to 41 to see a VPN warning. The command exits with status 1 for unresolved references and 2 for invalid input. A policy may include other VPNs that are absent on this edge. Rosetta reports that as a review item when at least one VPN matches. A branch can use policy redirection without a static SIG route.

## Read and recreate the edge settings

```sh
rosetta parse iosxe_sdwan fixtures/devices/managed/regional-sig.cfg > branch.json
rosetta translate iosxe_sdwan branch.json
```

For Manager CLI add-on syntax, use the explicit mode exits shown below.

```text
ip sdwan route vrf 1 0.0.0.0/0 service sig
sdwan service sig vrf global
 ha-pairs
  interface-pair Tunnel601 active-interface-weight 1 Tunnel602 backup-interface-weight 1
 exit
exit
```

```python
from pathlib import Path
from opennv_rosetta import parse, parse_cli_addon, render_cli_addon

branch = Path("fixtures/devices/managed/regional-sig.cfg").read_text()
device = parse("iosxe_sdwan", branch)
addon = render_cli_addon(device)
assert parse_cli_addon(addon) == device
```

| Setting | What Rosetta checks | What still needs a lab |
|---|---|---|
| Service route | A canonical IPv4 network and a service VPN. Repeating the same route in one VPN fails. | Cisco shows a default route. Verify specific networks, host routes and multiple prefixes in the target Manager preview. |
| Tunnel pairs | The service context can be global or numeric. Within it, a tunnel can appear in only one role in one pair. | Confirm that the release supports the selected context and that both GRE or IPsec tunnels reach the intended provider. |
| Weights | Each side can have its own weight from 1 through 255. Omission remains distinct from an explicit 1. | Check flow distribution across multiple active pairs, then repeat after each failure. |
| Controller policy | Site ranges, direction, declared VPN membership and explicit SIG fallback. | Check actual policy receipt and which path wins when policy and routes coexist. |

The new edge model uses service VPNs 1–511 and 513–65525 as a conservative subset across releases. It accepts tunnel numbers 1–2147483647 as a parser bound. Check reserved tunnel IDs and available numbers on the intended platform. Rosetta models the service routes and tunnel pair references here. Provider credentials, tunnel construction, deletion commands and policy activation are outside this example.

## Evidence and lab plan

Cisco's [SIG integration guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/security/security-configuration-guide/secure-internet-gateway.html) shows the service route and global HA context. Its [qualified interface commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-interface-commands.html) show numeric contexts, independent weights and a two-pair example. The [central policy guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/26x-later/policies/policies-configuration-guide/sd-wan-centralized-policy/config-centralized-policies.html) describes site ranges, VPN limits and the default drop for data packets. The [research cases](../fixtures/research/iosxe_sdwan.json) record the assumptions behind each variation. The [expected models](../fixtures/typed/iosxe_sdwan.json) and [tests](../tests/opennv/test_managed_sig.py) check them offline.

On an isolated, onboarded edge, compare the Manager preview with the expected service VPN, provider tunnels and policy direction. Verify receipt on the edge. Test matching and unmatched synthetic flows, a single tunnel failure, loss of every tunnel and recovery. Compare an explicit fallback with a strict policy. Cisco's [SIG fallback guide](https://www.cisco.com/c/en/us/support/docs/routers/sd-wan/218379-configure-traffic-redirection-to-sig-wit.html) explains why normal routing can send traffic outside inspection. Check both established and new flows, restore the previous revision and record a sanitized result. No Controller activation or live provider test has been performed for these examples.
