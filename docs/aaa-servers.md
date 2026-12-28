# Typed AAA server subset

`opennv_rosetta.aaa_servers` models non-secret RADIUS and TACACS+ server endpoints and named server groups. It preserves protocol, address, optional port and retry settings, server priority, disabled state, group membership order, and supported group VRF context. The data object is immutable and can be serialized with `AAAConfig.data()`.

The [method-list profile](aaa-method-lists.md) covers selected login and EXEC authorization lists. Accounting and line bindings remain outside this model. It also rejects shared secrets, even if a native example contains a placeholder. Secret material is never represented or emitted by this module. The parser accepts only the documented profiles and fields in its type. Unsupported AAA lines fail closed.

## Supported profile coverage

| Profile | Server and group details retained |
| --- | --- |
| IOS / IOS XE | Named RADIUS server address and auth/accounting ports; RADIUS or TACACS+ group members. |
| NX-OS | RADIUS/TACACS+ host endpoints, AAA groups, and group `use-vrf`. |
| EOS | RADIUS/TACACS+ hosts and groups. The parser requires a host declaration before a group references it. |
| IOS XR | RADIUS/TACACS+ host endpoints; RADIUS `server-private` port settings; named groups. |
| VyOS | Per-server RADIUS/TACACS+ port, timeout, disabled state, and RADIUS source address. |
| SONiC | `RADIUS_SERVER` and `TACPLUS_SERVER` CONFIG_DB entries with supported per-server port, timeout, retransmit, priority, and VRF fields. |

Only fields that have a direct mapping in the selected profile are accepted. Review NX-OS feature prerequisites such as `feature tacacs+` separately. The renderer never enables a feature implicitly. An overlay cannot change existing AAA servers or group order. Review a full replacement separately. NX-OS and EOS groups must reference previously configured server hosts. The SONiC subset omits `passkey`, global secret settings and source-interface leafrefs. It also avoids inferring that a SONiC server group exists. Upstream CONFIG_DB stores ordered server priority on individual rows.

## API

```python
from opennv_rosetta.aaa_servers import parse, render

typed = parse("eos", "radius-server host 192.0.2.50\n"
              "aaa group server radius LAB-RADIUS\n"
              " server 192.0.2.50\n")
candidate_data = typed.data()
same_native_shape = render("eos", candidate_data)
```

Use documentation-only addresses such as `192.0.2.0/24` in fixtures. The parser does not contact a server and does not test reachability, client secrets, peer protocol compatibility, authentication outcomes, or changes to an operator's login path.

## Source references

- [Cisco IOS XE RADIUS configuration guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/radius/radius-configuration-guide/radius.html) documents RADIUS hosts, ports, and named groups.
- [Cisco IOS TACACS+ configuration guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_tacacs/configuration/15-s/sec-usr-tacacs-15-s-book/sec-cfg-tacacs.html) documents TACACS+ server-group syntax.
- [Cisco NX-OS Security Command Reference](https://www.cisco.com/c/en/us/td/docs/switches/datacenter/nexus6000/sw/command/reference/security/n6k-sec-cr/n6k-sec_cmds_u.html) documents host and group commands, including the group VRF option. Command availability varies by Nexus family and release.
- [Arista EOS User Security](https://www.arista.com/en/um-eos/eos-user-security) documents RADIUS and TACACS+ host configuration and server groups.
- [Cisco IOS XR AAA command reference](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/security/b-system-security-cr-ncs5500/authentication-authorization-and-accounting-commands.html) documents group and server endpoint commands. Exact keyword support varies across XR platforms and releases.
- [VyOS Login and User Management](https://docs.vyos.io/en/rolling/configuration/system/login.html) documents per-server RADIUS/TACACS+ port, timeout, and disable settings, plus the RADIUS source address. The documented `key` leaf is intentionally excluded here.
- [SONiC RADIUS configuration](https://github.com/sonic-net/SONiC/blob/master/doc/aaa/radius_authentication.md) and [SONiC TACACS+ authentication](https://github.com/sonic-net/SONiC/blob/master/doc/aaa/TACACS%2B%20Authentication.md) describe the protocols and operational scope. Field spellings and type bounds are checked against the pinned [RADIUS YANG model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-radius.yang) and [TACACS+ YANG model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-tacacs.yang).

These references establish command and schema shapes, not universal platform support. Check the target model, software release, management VRF, server reachability, and authentication fallback design before deployment.

## Named RADIUS groups on IOS and autonomous IOS XE

The [IOS examples](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=120) and [Catalyst IOS XE guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/radius/radius-configuration-guide/radius.html) reference a named RADIUS endpoint with `server name` inside the group. Define endpoints before referring to them. The [regression tests](../tests/opennv/test_radius_group_names.py) exercise explicit group order and missing declarations.

Use the `radius-group-two-named-members-ordered` cases in the [IOS](../fixtures/research/ios.json) and [autonomous XE](../fixtures/research/iosxe.json) collections to compare the definition order with the configured group order. Keep those orders independent. The ordered `member` list stores all references. The `named-member` subset records exactly which ones used the explicit `name` keyword. These fragments omit key material, method lists and line activation. Check authorization and recovery access separately before changing a login path.
