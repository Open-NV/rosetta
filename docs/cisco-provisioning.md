# Cisco startup provisioning subset

The `cisco-provisioning` projection models offline startup settings for classic IOS AutoInstall, IOS XE CNS initial configuration and manual HTTPS PnP profiles, and NX-OS perpetual POAP. Parsing and rendering only inspect or emit configuration text. They do not contact a TFTP server, CNS engine, PnP cloud or POAP service and do not install or download a configuration.

## Supported configuration

### Classic IOS AutoInstall

The bounded IOS subset accepts `service config` with a single `boot network tftp://<IPv4>/<filename-or-path>` setting. It validates the IPv4 address and each path component. Credential-bearing URI authorities, query strings, traversal components and encoded traversal forms reject. The projection does not model FTP/RCP credentials, host-specific files, DHCP/BOOTP bootstrap, or server-side files. Cisco documents `service config` and `boot network` as network configuration autoload settings. Their behavior is startup or reload related and requires a reachable server and file.

### IOS XE CNS initial configuration

The projection accepts `cns config initial <host-or-IPv4>`, optional `encrypt`, numeric port, `syntax-check`, and `no-persist`. Other documented CNS options such as `page`, `source`, `status`, `event`, and `inventory` remain unconsumed by this subset. Cisco describes this as a first-boot initial-configuration operation. `no-persist` suppresses automatic writing of the downloaded configuration to NVRAM. `encrypt` depends on an image supporting SSL. Treat the server reference and startup behavior as manual review requirements.

### IOS XE HTTPS PnP transport profiles

The subset supports named `pnp profile` entries containing an HTTPS primary or backup transport with a hostname, IPv4 or IPv6 endpoint, optional port, source interface, and local/remote trustpoint names. A profile can contain one primary, one backup, or both in that order. A backup-only fragment is preserved and round-trips, while closed-world reference checking reports `pnp-primary-transport`. It is incomplete for use as a complete profile. Endpoint text is restricted to a hostname or bare IP address, so credentials, URL paths, query strings and other URI metadata reject. The port range is 1–65535. Trustpoint definitions and certificates are external to this projection and remain unresolved for manual review.

`source-interface` must resolve against interface declarations for a clean closed-world check. A missing interface produces `pnp-source-interface`. Each configured trustpoint produces an external trustpoint reference issue because this projection does not model PKI stores or certificate material.

### NX-OS perpetual POAP

The projection models only `boot poap enable` and `no boot poap enable`. Cisco documents the positive command as making POAP run on reload even when a startup configuration exists. This is a persistent boot behavior and produces a manual review issue. It does not describe DHCP/TFTP service configuration, a POAP script, or other boot-time provisioning inputs.

## References and review

- [Cisco IOS 15.1S Managing Configuration Files](https://www.cisco.com/en/US/docs/ios-xml/ios/config-mgmt/configuration/15-1s/cm-15-1s-book.pdf#page=45) — network configuration loading and `boot network` plus `service config`. The [Cisco IOS AutoInstall guide](https://www.cisco.com/c/en/us/td/docs/ios/fundamentals/configuration/guide/TIPs_Conversion/cf_15_1s_book/cf_autoinstall.html) describes bootstrap dependencies and the TFTP network configuration flow.
- [Cisco IOS XE Gibraltar 16.11 CNS Configuration Guide, page 18](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/cns/configuration/xe-16-11/cns-xe-16-11-book.pdf#page=18) — initial configuration command syntax and first-boot behavior, including `no-persist` and SSL-dependent `encrypt`.
- [Cisco IOS XE Everest 16.6 Network Plug and Play Agent Configuration Guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/pnp/configuration/xe-16-6/pnp-xe-16-6-book.pdf#page=37) — manual HTTPS profile syntax, primary/backup transport, interface selection and local/remote trustpoint roles.
- [Cisco Nexus 9000 NX-OS 10.5(x) Fundamentals Configuration Guide: Using POAP](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/configuration/fundamentals/cisco-nexus-9000-series-nx-os-fundamentals-configuration-guide-release-105x/m-using-poap.html) — POAP boot behavior. The command reference gives the `boot poap enable` syntax.

Research fixtures use documentation-only addresses and synthetic names. Check exact platform/release support, bootstrap server availability, file integrity, certificate validation and the intended reload behavior before deployment. The model and tests are offline checks only.
