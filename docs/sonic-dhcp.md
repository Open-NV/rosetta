# SONiC DHCPv4 server configuration

A switch can store DHCP settings that never produce an address pool. Rosetta
checks the form of the configuration first. Run `rosetta check-device sonic config.json` on a complete candidate to find missing dependencies and
allocation risks before checking leases.

## Correcting a saved configuration

Use `enabled` or `disabled` for server state. Use a JSON array even for a
single match, range name, option name or IP address. The following complete
example gives one port two candidate addresses.

```json
{
  "VLAN": {"Vlan100": {"vlanid": "100"}},
  "VLAN_INTERFACE": {"Vlan100": {}, "Vlan100|192.0.2.1/24": {}},
  "PORT": {"Ethernet0": {"admin_status": "up", "lanes": "0,1,2,3", "speed": "100000"}},
  "VLAN_MEMBER": {"Vlan100|Ethernet0": {"tagging_mode": "untagged"}},
  "DHCP_SERVER_IPV4": {
    "Vlan100": {
      "gateway": "192.0.2.1",
      "lease_time": "3600",
      "mode": "PORT",
      "netmask": "255.255.255.0",
      "state": "enabled"
    }
  },
  "DHCP_SERVER_IPV4_PORT": {
    "Vlan100|Ethernet0": {"ips": ["192.0.2.51", "192.0.2.52"]}
  }
}
```

Use the actual port lanes for your switch. The Ethernet port's
`admin_status` still takes `up` or `down`. The DHCP server uses a different
type. Older Rosetta examples used the port's spelling for the server and
stored lists as strings. The [original database captures](../fixtures/captures/sonic/campaigns/sonic-dhcp-6/manifest.json)
remain available for inspection. Typed conversion now rejects those inputs.
Review the intended service state and convert the list fields
`customized_options`, `range`, `ranges`, `ips` and `matches` before retrying.

Use `DHCP_SERVER` for relay targets, `DHCPV4_RELAY` for the
[relay settings](dhcp-relay.md) and `DHCP_SERVER_IPV4` for a local server.
The server also supports optional custom option definitions and their
`always_send` flag. A named range contains one address or two inclusive
endpoints. A binding selects either explicit addresses or named ranges.

## How Rosetta checks allocation

* In `PORT` mode, check the assigned port belongs to the serving VLAN.
  Review duplicate pools across ports.
* In `MATCH` mode, a rule can match the vendor class (option 60), the
  circuit ID from the relay, or both. Both conditions must hold when present.
  The circuit must resolve to a unique port alias, aliasless Ethernet name
  or PortChannel in the VLAN. Check the 255-byte encoded limit, including
  the switch name and colon prepended to the circuit ID by the generator.
* A two-condition rule takes priority over a matching single condition, in
  either input order. Two equally specific rules that can select the same
  client are ambiguous. For example, one class-only rule and one circuit-only
  rule can both select a phone on that port.
* Distinct classifiers can share an identical pool. Partially overlapping
  pools conflict, even if they share only one address. Adjacent intervals
  within one binding are combined before comparison.
* Check the VLAN's actual IPv4 prefixes. A gateway alone cannot substitute for
  the VLAN interface. Review missing, ambiguous or mismatched prefixes, pools
  that contain a local address and active servers with no usable allocations.
  Disabled scopes retain their settings without participating in selection.

## What we measured

| Check | Result |
| --- | --- |
| [SONiC VS database](../fixtures/captures/sonic/campaigns/sonic-dhcp-yang-20/manifest.json) | All 20 corrected configurations read back unchanged. |
| [Image's YANG validator](../fixtures/captures/sonic/dhcp/dhcp-schema.json) | All 20 and eight allocation controls passed. Two invalid states and five malformed list fields failed. |
| [Pinned upstream pool generator](../fixtures/captures/sonic/dhcp/dhcp-gen.json) | All 18 enabled examples produced pools. The two disabled examples produced none. Four allocation controls raised errors and four produced no pools. |

[Repeat the checks](../lab/sonic/README.md#dhcp-server-and-binding-combinations)
on the pinned build. The pool check exercised upstream Python functions in
the isolated image. It bypassed the running database connector, option catalog,
template rendering and Kea startup. The separate client test below uses the generated server configuration.
SmartSwitch midplane and DPU allocations remain outside this profile.

The [server YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server-ipv4.yang),
[relay target YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-dhcp-server.yang)
and [pool generator](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/dhcpservd/dhcp_cfggen.py)
document the separation between stored tables, typed fields and generated pools.

## What reached the clients

A DHCP server can issue a valid address and still leave a client without
DNS. In the [DNS example with an invalid value](../fixtures/captures/sonic/campaigns/sonic-dhcp-lease-16/sonic-dhcp4-lease-dns-invalid.json),
the switch stored `resolver.example` as a string. The generator expects an
IPv4 address for option 6. Kea acknowledged the lease without a DNS server.
With `203.0.113.53`, the client received that address.

All [36 outputs passed the packaged schema](../fixtures/captures/sonic/dhcp/lease-schema.json).
The [relay test](../fixtures/captures/sonic/dhcp/leases.json) recorded 45
successful allocations and 45 successful rebinding requests. Eleven negative
cases each sent two discoveries. The server counted all 22 and sent no offers
for them. In the single-address test, the second client received an offer
only after the first released the lease.

| Setting | Observed result |
| --- | --- |
| Server mask of /25 on a /24 VLAN interface | The client received /24. A matching /25 VLAN and server produced /25. |
| Port and vendor class together | The specific rule won over the class-only fallback in both rule orders. The other port received the fallback address. |
| Port alias | The configured alias matched. Using the physical name instead got no offer. |
| Options 3, 15 and 224 as custom entries | The generator ignored those entries. The server gateway still supplied the router address. |
| Option 147 | With `always_send` off, only the client requesting the option received it. With it on, both clients received it. |
| Options 148 and 149 | The clients received the configured two-byte and four-byte integers in network byte order. |

Run `rosetta check-device sonic config.json` to flag conflicting masks,
unsupported option codes, values that the generator cannot encode, type
overrides and duplicate option codes within a server. The
[pinned catalog](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-dhcp-utilities/dhcp_utilities/dhcpservd/dhcp_option.csv)
can differ on other releases. The custom option numbers are lab examples.

The [lab](../lab/sonic/leases/README.md) ran the upstream generator with
Rosetta's rendered tables and a separately installed Kea 2.2.0 inside an
isolated SONiC VS guest. It used a synthetic relay. The database readback,
schema check and lease test ran separately. We still need to verify live
switch integration, real relay identifiers, direct unicast renewal, expiry
and lease database recovery after restart.
