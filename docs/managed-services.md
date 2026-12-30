# Managed IOS XE Catalyst SD-WAN services

This projection is restricted to `iosxe_sdwan`. It models a narrow native
configuration subset for AppQoE TCP optimization, router-local service-chain
definitions, and selected SSL proxy settings. It does not model a Manager
policy, device template, certificate, trustpoint, key, or secret.

The autonomous XE inventory keeps application optimization and service
insertion open. The [CSR and ASR AppNav-XE guide](https://www.cisco.com/c/en/us/td/docs/routers/access/4400/appnav/csr-asr/appnav-book/csr_detail_config.html)
describes interception for WAAS. Cisco lists [WAAS software](https://www.cisco.com/c/en/us/support/routers/wide-area-application-services-waas-software/series.html)
as out of support since October 2023. This project excludes that legacy
path. Qualifying an autonomous implementation requires a supported service,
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
