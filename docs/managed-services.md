# Managed IOS XE Catalyst SD-WAN services

Use the `iosxe_sdwan` profile for AppQoE optimization, service nodes,
router-local service chains and selected SSL proxy settings. These examples
cover configuration saved on an edge device. Keep Manager templates, central
policies and certificate provisioning separate.

On autonomous XE, Rosetta can read and write [UTD service insertion](iosxe-utd-service.md).
The Catalyst 8000V lab rejected those settings. Application optimization
remains open. The [CSR and ASR AppNav-XE guide](https://www.cisco.com/c/en/us/td/docs/routers/access/4400/appnav/csr-asr/appnav-book/csr_detail_config.html)
describes interception for WAAS. Cisco lists [WAAS software](https://www.cisco.com/c/en/us/support/routers/wide-area-application-services-waas-software/series.html)
as out of support since October 2023. This project excludes that legacy
path. Qualifying autonomous optimization requires a supported service,
a release-specific configuration and an independent forwarding check.

## AppQoE TCP optimization

The adapter places AppQoE under `sdwan`.

```text
sdwan
 appqoe tcpopt enable
```

The disabled form is `no appqoe tcpopt enable` under the same context. Cisco
recommends configuring TCP optimization on both WAN Edge routers. This leaf
does not define traffic matching, service-node placement, or the complete
AppQoE deployment. Cisco documents the feature from IOS XE SD-WAN 16.12.1d and
shows both direct and nested `appqoe` submode forms in its [AppQoE command
reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html).

## Check an AppQoE cluster

The [controller](../examples/appqoe/controller.cfg) sends traffic to two
external service nodes at site 42. Each node has two addresses that serve
different purposes. The controller uses the Ethernet address to reach the
node. The node uses a separate virtual port group to reach its own local
optimization service.

Run these checks from the repository root with Rosetta installed.

```sh
rosetta check-appqoe examples/appqoe/controller.cfg \
  examples/appqoe/external-node.cfg examples/appqoe/external-node-b.cfg

rosetta check-appqoe examples/appqoe/controller-v6.cfg \
  examples/appqoe/external-node-v6.cfg
```

The first comparison matches two nodes. The second matches one over IPv6.
Both return `passed_cluster_checks` set to `true` and list the live checks
under `reviews`. Omit the second node from the first command to see
`appqoe-configured-node-missing`. The command exits with status 1 for
a mismatch. Reports omit addresses, group names and file paths.

| Check | What can go wrong |
|---|---|
| Group names | The context refers to a controller group or service node group that the file never defines. |
| Site and identity | A node belongs to a different site, or two devices claim the same system IP. |
| Service VPN | The controller address is missing from the specified VPN, or the controller uses an unsuitable VPN. |
| Ethernet addresses | A configured node has no matching file, two files claim the same endpoint, or the address belongs to the private virtual connection. |
| Local service | A node lacks an enabled virtual port group, the private service address falls outside its subnet, or the file omits the expected TCP and service resource settings. |

**Why group names matter.** In the [Cisco 17.x IPv4 controller example](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=46),
the groups defined above the service context have different names from
those referenced inside it. We used matching names in our examples and
[kept the mismatch as a test](../tests/opennv/test_appqoe_cluster.py).
Rosetta reports both unresolved references and leaves the input unchanged.

This check expects one enabled external controller context, one explicit
node group with 1–64 addresses, and a file for each Catalyst 8000V service
node. It checks the service-facing Ethernet address in the controller's
dedicated VPN and the node's VPN 0 Ethernet address. The examples specify
`no shutdown`. Dynamic discovery, multiple groups and partial files need
separate review. [Cisco's release restrictions](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=37)
require external nodes for an IPv6 control plane with IOS XE 17.14.1a and
Manager 20.14.1 or later on supported devices. The family used to control
the cluster is separate from the family of the traffic it optimizes.

### Review a single router

For [an integrated service node](../examples/appqoe/integrated.cfg), use
the device check. It reports that peer policy, resources and deployment
still require review. To see each setting, parse the same file.

```sh
rosetta check-device iosxe_sdwan examples/appqoe/integrated.cfg
rosetta parse iosxe_sdwan examples/appqoe/integrated.cfg
```

Rosetta keeps explicit enable and disable settings for TCP optimization,
data redundancy elimination (DRE) and HTTP CONNECT. It accepts the
[qualified CLI forms](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-appqoe-commands.html) for
ports 80, 8080 and 8088 and preserves their order. The output groups these
controls under one `sdwan` heading. Controller and node groups stay at
global scope. The older [integrated example](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=27)
omits the `appqoe` keyword in group headers. Rosetta accepts this spelling
only when a matching AppQoE service context identifies both groups.

**Evidence.** These are synthetic examples based on Cisco documentation.
The local Catalyst 8000V image runs in autonomous mode. We have no onboarded
managed edge for this test. Check Manager's preview, compare both device
configuration views, verify cluster health and measure traffic optimization
before and after a node failure. Check site membership, routing, matching
MTUs and symmetric traffic flow as described in
[Cisco's deployment guidance](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/configuration/appqoe/ios-xe-17/appqoe-book-xe.pdf#page=40).

## Service chains

The projection accepts chain names `SC1` through `SC16`, configured VPN names,
up to four ordered service types, and Ethernet handoffs with IPv4 or IPv6
addresses. Service sequence numbers determine traffic order. Each service uses
the documented HA-pair count argument and active/backup transmit or receive
Ethernet endpoints. Tunnel-interface attachments are excluded. Service
types are the documented firewall, intrusion-detection,
intrusion-detection-prevention, and `netsvc1` through `netsvc10` values.

The native configuration is nested under `sdwan`.

```text
sdwan
 service-chain SC1
  service-chain-vrf 101
  service firewall
   sequence 100
   service-transport-ha-pair 1
    active tx ipv4 192.0.2.50 GigabitEthernet 1
```

The service-chain projection targets 17.13.1a and later. It accepts a
single-token `service-chain-description` of up to 64 characters. Cisco
documents chain enablement and endpoint tracking as on by default. The
renderer omits unspecified settings and preserves explicit enable or disable
commands. All endpoints must be reachable through the configured service VPN.

Cisco defines the HA argument as a count between one and eight, with up to
four pairs per family in a dual-stack deployment. The available examples show
a single pair. Rosetta currently requires count one, one address family per
service and an active endpoint for each configured direction. It rejects larger
counts and repeated pair headers until the native structure is confirmed.
Check endpoint tracker routes and the limit of one tracked address per family
per interface on the target.

The source is Cisco’s [IOS XE SD-WAN service insertion command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-service-insertion-commands.html).
The chain VRF must be configured and all service endpoints must be reachable
through it. The native chain definition alone does not create the centralized
control policy needed to insert traffic into a chain. Cisco says service
chaining and AppQoE cannot be configured on the same device. Keep these
features in separate device candidates.

There is a syntax inconsistency in Cisco’s qualified reference. The formal
`service-transport-ha-pair` grammar describes an `interface port-number
interface-name` sequence, while the reference example shows
`GagabitEthernet 1` (misspelled) and a [Cisco tracker example](https://www.cisco.com/c/en/us/support/docs/routers/sd-wan/222761-understand-catalyst-sd-wan-tracker-usabi.html) uses
`GigabitEthernet3`. This projection renders the qualified reference’s example
shape (`GigabitEthernet 1`). Verify that handoff form against the target cEdge
release before deployment.

## SSL proxy

An autonomous router enrolled in Manager through SD-Routing uses the
[IOS XE device model](xe-sd-routing-scope.md). The controller-mode model below keeps
a separate set of settings even where the CLI spelling overlaps.

The SSL proxy subtree supports its local enable toggle and documented
settings for minimum TLS version, failure mode, revocation checking, and
certificate outcome actions. It deliberately rejects trustpoint labels,
certificate bundles, RSA/EC key configuration, and other certificate values.
These commands are documented in Cisco’s [SSL proxy command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html),
qualified for IOS XE Catalyst SD-WAN CLI templates from 17.2.1v. `sslproxy` is
a global configuration command. The `enable` command and the settings below it are entered
in SSL proxy configuration mode. The proxy defaults to disabled. The following fragment sets a minimum TLS version and a failure mode.

```text
sslproxy
 enable
 settings minimum-tls-ver tlsv1.2
 settings failure-mode close
 settings certificate-revocation-check ocsp
```

The model leaf is named `minimum-tls-version`. Its native command spelling is
`settings minimum-tls-ver`. The presence of SSL proxy settings does not
configure which traffic is decrypted or provide the Manager-controlled
certificate workflow.

## Review before rollout

- Confirm the configured service VPN exists and that every handoff address is
  routable in that VPN.
- Confirm HA pair direction, active/backup roles, interface mapping, and the
  service node’s actual Ethernet attachment. Verify tracker names and routes
  separately when endpoint tracking is requested.
- Confirm service order and the central control policy in SD-WAN Manager.
- Confirm AppQoE is configured on both WAN Edge endpoints when the design
  requires dual-ended TCP optimization.
- Validate SSL proxy policy and certificate provisioning in SD-WAN Manager.
- Confirm the target cEdge release supports the exact qualified CLI subset.
