# Review the TLS proxy on an IOS XE SD-Routing router

Use `iosxe` for an autonomous Catalyst 8000V or 8300 enrolled in Cisco SD-WAN Manager through **SD-Routing**. Use [`iosxe_sdwan`](managed-services.md#ssl-proxy) for a controller-mode WAN edge. Both can use the word `sslproxy`. Select the profile from the device role. Rosetta keeps the two models separate and refuses to move a proxy from one role to the other.

Cisco's [SD-Routing command reference](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/command/reference/sd-routing-cr-book/m-sd-routing-enterprise-security-ssl-proxy-yang-commands.html) shows `sd-routing` and `sslproxy` as separate top-level sections. The [security guide](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/b-security-configuration-sd-routing/sd-routing-cisco-ssl-proxy-1714x.html) identifies IOS XE 17.14.1a as the first release for this workflow. The guide leaves standalone, unmanaged configuration unresolved.

Cisco's [C8000V deployment guide](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/config/c8000v-installation-configuration-guide/cisco-catalyst-8000v-virtual-routers/introduction.html) explains the different operating modes. The [17.14 release notes](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/Release-Notes/c8000v-releasenotes-17-14.html) and [17.18 policy group guide](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/1718x/sd-routing-policy-groups-1718x.pdf) tie the proxy to the Manager policy workflow.

**Tested offline only.** We have no readback from an enrolled router. The examples exercise device configuration. They cannot confirm certificate installation, Manager policy, traffic selection or decryption.

## Try it offline

The [sample](../examples/iosxe-sd-routing-tls.cfg) names a lab signing trustpoint and a local bundle file. It includes neither the file contents nor credentials. Its Ethernet uplink is deliberately shut down.

```sh
work=$(mktemp -d)
rosetta parse iosxe examples/iosxe-sd-routing-tls.cfg > "$work/proxy.json"
rosetta translate iosxe "$work/proxy.json" > "$work/proxy.cfg"
rosetta check-device iosxe examples/iosxe-sd-routing-tls.cfg --readback "$work/proxy.cfg"
```

Expect the same structured settings and exit code 1. The final command flags the disabled uplink, the possibility of dropping traffic after a proxy failure and the need to verify enrollment, trust and consent. The comparison uses the file Rosetta just wrote. No router is contacted.

## What survives the conversion

| Device input | What Rosetta checks |
| --- | --- |
| `sd-routing` | Explicit enablement, site and system IDs, organization name, validator name or IPv4 address, port, Ethernet uplink, template name and explicit `no ipv6-strict-control` |
| `sslproxy` | Activation if supplied, trustpoint label, a local PEM filename under `/bootflash/vmanage-admin/`, configured RSA size, EC curve and lifetime in days |
| `settings` | Minimum TLS version, failure action, expired and untrusted certificate decisions, OCSP selection, unknown certificate status and explicit drops for unsupported ciphers or protocols |

The OpenNV extension stores these fields under `xe-sd-routing`. Missing activation stays unspecified. A missing named WAN interface or signing trustpoint is an unresolved reference. A matching label alone cannot establish that the signing certificate is installed. Inline keys, certificate contents and unknown settings are rejected. This extension has no OpenConfig export.

The [five independent model examples](../fixtures/typed/iosxe.json) start with `tlsproxy-sdr-`. The [17 device examples](../fixtures/hardware/iosxe.json) start with `iosxe-sdr-tls-`. Each device example records its source, assumptions and verification steps. The [26.x onboarding guide](https://www.cisco.com/c/en/us/td/docs/routers/sd-routing/26-x/sd-routing-onboard-routing-devices-to-sd-wan-manager.html) describes the alternative validator forms. The `unknown-status` spelling and numeric ceiling for certificate lifetime use the [related command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-ssl-proxy-commands.html) as assumptions pending SD-Routing readback. Historical protocol versions and certificate exceptions are included to catch configuration changes.

```sh
python -m tools.replay_snippets --platform iosxe --feature 'TLS inspection'
```

## What an enrolled lab still needs to verify

- Confirm the exact software version, device role, Manager assignment, resource requirements and time synchronization. Cisco lists eight vCPUs and at least 8 GB of memory for the virtual router.
- Compare the Manager preview with `show sd-routing running-config` and [`show sslproxy status`](../fixtures/operations/iosxe.json). Verify the signing reference, policy selection, consent and exclusions separately.
- Use only authorized synthetic clients. The cited release excludes IPv6 traffic, TLS session resumption, renegotiation and client certificate authentication. Check the failure action independently of [UTD service insertion](iosxe-utd-service.md).
- The Manager workflow is not a portable local CLI block or API/YANG payload. Before adding a Manager policy fixture, obtain a supported schema or sanitized export for that release. Keep private keys, certificates, client data and production identifiers out of contributions.
