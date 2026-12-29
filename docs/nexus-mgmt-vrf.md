# NX-OS resolver and syslog VRF settings

This support keeps NX-OS `ip name-server ... use-vrf ...` entries separate
from unscoped `system.config.name-server` values. The typed path is
`system.config.nxos-name-server`, grouped by the fallback VRF and preserving
address order. Cisco documents `use-vrf` as a fallback for reaching that
server when it is not reachable in the resolver's configured VRF. It is not a
VRF context selector. A single model cannot mix scoped and unscoped name-server
entries because render grouping would discard their input order. The scoped
form accepts at most six addresses total, rejects duplicate addresses across
fallback scopes, and rejects a noncontiguous VRF sequence that grouping would
reorder.

The [Nexus 9000 NX-OS 10.7 DNS guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_dns.html)
documents up to six name servers and the `use-vrf` option. It describes
per-VRF DNS clients and `use-vrf` as a fallback VRF for reaching a configured
server. The modeled global-configuration subset accepts IP literals followed
by `use-vrf`. It excludes `source-interface` or a DNS client configured
inside `vrf context`. The existing domain name remains in
`system.config.domain-name`.

Syslog VRF settings use the existing `system.config.log-server` row. The
optional `facility` field extends that row. `logging server HOST` is preserved as the canonical form with
default settings omitted. The [NX-OS 10.7 system message logging guide](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus9000/sw/107X/config-guides/sys-mgmt/cisco-nexus-9000-series-nx-os-system-management-configuration-guide-release-107x/m-configuring-system-message-logging-10x.html)
documents up to eight IPv4 or IPv6 servers, severity 0 through 7, and recommends
the management VRF. Its documented facility default is `local7`. The companion
[NX-OS 10.7 troubleshooting guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/troubleshooting/cisco-n9000-series-nx-os-troubleshooting-guide-release-10-7-x/troubleshooting-fundamentals-and-methodology/symptoms.html)
shows `logging server 192.0.2.1 6 facility local1` and uses `show logging
server` for verification. The [NX-OS 10.4 configuration command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/104x/command-reference/config/b_n9k_config_commands_104x.pdf#page=3244)
lists `use-vrf` and `facility` among repeatable server options. Since the 10.7
system guide prints the shorter `severity use-vrf` syntax, the combined
facility-and-VRF spelling should still be checked on the target release.

These fixtures validate syntax and typed round trips only. They do not prove
management reachability, DNS response behavior, syslog delivery, or a device's
accepted feature set.
