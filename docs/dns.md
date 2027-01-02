# DNS search order and host mappings

A search list affects how a device resolves a short hostname. If both `printer.z.lab.invalid` and `printer.a.lab.invalid` exist, changing which suffix the device tries first can change the answer. Rosetta preserves search order and reports a change if the device returns the entries in a different order.

## Translate an ordered list

From the [checkout with Rosetta installed](../README.md#try-it-with-python-311-or-newer), start with [two NX-OS commands](../fixtures/devices/dns-order/nxos.cfg).

```text
ip domain-list z.lab.invalid
ip domain-list a.lab.invalid
```

```sh
rosetta parse nxos fixtures/devices/dns-order/nxos.cfg --openconfig > search.json
rosetta translate vyos search.json --openconfig
```

The [OpenConfig file](../fixtures/devices/dns-order/openconfig.json) contains the suffixes in the supplied order.

```json
{
  "openconfig-system:system": {
    "dns": {
      "config": {
        "search": ["z.lab.invalid", "a.lab.invalid"]
      }
    }
  }
}
```

The [VyOS output](../fixtures/devices/dns-order/vyos.cfg) keeps that order.

```text
set system domain-search z.lab.invalid
set system domain-search a.lab.invalid
```

The [seven native examples](../fixtures/devices/dns-order/) cover IOS, standalone IOS XE, NX-OS, IOS XR, EOS, VyOS and SONiC. Rosetta checks all 49 source and destination pairs offline, including seven same-system checks. It refuses a search-list translation for managed IOS XE until its controller syntax is verified.

## What the virtual devices returned

| Test | Result | Still to verify |
|---|---|---|
| [Arista cEOS 4.35.8M](../fixtures/captures/eos/dns-order/observations.json) | Two reads at each step preserved suffix order. Removing the first suffix and adding it again moved it to the end. Both static host address lists came back in ascending order in all three steps that included them. Removing the test settings cleared all selected lines. | DNS queries, actual address selection and the source used with an active interface |
| [SONiC VS](../fixtures/captures/sonic/campaigns/sonic-dns-order-5/manifest.json) | All five examples matched CONFIG_DB, including the nonalphabetical list and a one-item array. | Service configuration, resolver queries and persistence after a restart |

The switch stored a source setting for Loopback51 even though the lab never configured that interface. Rosetta flags the missing interface. It also keeps the static address order difference visible. To reproduce the result, compare the input with the selected lines the switch returned.

```sh
rosetta check-device eos fixtures/devices/dns-order/eos-input.cfg \
  --readback fixtures/devices/dns-order/eos-returned.cfg
```

Expect exit code 1 and `dns/static-host` in `changed_fields`. This comparison cannot tell which address a client would choose. The switch accepted every command and two of five steps matched the full expected configuration.

To replay the saved examples, run `python -m tools.replay_snippets --feature 'Domain and resolver' --jobs 2`. With the [local lab images](../lab/README.md#parallel-lab-batches), run `python -m lab.batch --eos dns-order --sonic campaign-dns-order-5.json`. The batch reports the three differences and returns a nonzero status on the tested build.

## Which DNS settings stay platform specific?

* On [IOS](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr/command/ipaddr-cr-book/ipaddr-i3.html) and [standalone IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-addressing/ip-addressing/m_vrf_aware_dns.html), `ip domain list vrf BLUE` sets a search list for BLUE. Global suffixes remain separate. Rosetta accepts the older IOS hyphenated spelling and emits the current spelling. [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/ip-addresses/b-ip-addresses-cr-ncs5500/m-host-service-and-application-commands-fretta.html#domain-list) uses `domain list`. Cisco documents that an explicit search list takes precedence over the configured default domain.
* On [Nexus 9000 NX-OS 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m_configuring_dns.html), `vrf context BLUE` owns the DNS client. A nested `ip name-server 192.0.2.52 use-vrf management` selects management for fallback. The six-server limit applies to a client across command lines. The source interface option requires platform support. Rosetta rejects mixed scoped and unscoped resolver lists within one client and repeated fallback groups that would change lookup order. Confirm static IPv6 syntax on the exact release.
* On [EOS](https://www.arista.com/en/um-eos/eos-switch-administration-commands), `ip domain lookup` with a source interface selects the source of a query. `ip host` and `ipv6 host` supply static addresses. Neither command establishes that the device forwards client queries.

The shared OpenConfig conversion refuses to drop the VRF, source or static-host information. Use the native Rosetta model to preserve these settings.

## DNS service settings

On autonomous IOS XE, `ip dns server` and `no ip dns server` set the local service state. A configured upstream name server or static host entry alone leaves that state unspecified. Confirm which clients may send queries before enabling the service.

The IOS XE static mapping subset accepts one IPv4 or IPv6 address per hostname. It does not model DNS views, spoofing, or service access controls. EOS proxy enablement is a service exposure decision and requires separate reachability and access-control review.

VyOS forwarding includes listener addresses, allowed client prefixes, upstream name servers, and `no-serve-rfc1918`. The projection requires at least one listener, one client prefix, and one upstream. Listener addresses must be assigned locally; this model cannot establish that interface prerequisite. It does not cover DNS-over-TLS, per-domain forwarding, source routing, or operational status.

## References

- [Cisco IOS DNS configuration guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/ipaddr_dns/configuration/15-mt/dns-15-mt-book/dns-config-dns.html) documents `ip dns server` and lookup commands.
- [Cisco IOS XE 17.x IP addressing guide, DNS configuration](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-addressing/b-ip-addressing/m_configuring_dns.html) documents static host mappings and resolver settings.
- [Arista EOS security advisory 61](https://www.arista.com/en/support/advisories-notices/security-advisory/12135-security-advisory-61) identifies `ip domain proxy` as the EOS DNS proxy control.
- [VyOS rolling DNS configuration](https://docs.vyos.io/en/rolling/configuration/service/dns.html) documents listener, allowed client, upstream server, and private-address filtering settings.

This is configuration syntax validation. It does not test DNS resolution, packet reachability, service ACLs, local listener ownership, or target-release behavior.

[VyOS rolling guest evidence](../fixtures/captures/vyos/edge-services/) confirms a committed listener, client prefix and upstream alongside OSPF settings. The isolated guest has no path to the upstream server. An exact readback still requires a review of DNS listeners and allowed client networks.

## Isolated VyOS forwarding trial

The [separate DNS probe](../lab/vyos/dns_probe/) used a local Ethernet
bridge with a guest-only client and a fixed upstream server. In
[trial 1](../fixtures/captures/vyos/dns-probe/trial-1/) VyOS rolling
2026.12.24-0014 committed all five settings. It returned the client
prefix before the listener, preserving the same typed model. Two allowed
UDP A requests received the synthetic answer. A request from outside the
permitted prefix between them did not reach the upstream.

The archived projection deliberately omits boot configuration, so offline
review still flags the pre-existing eth0 member. A real deployment also
needs review of the listener, allowed networks, routing and bridge topology.
