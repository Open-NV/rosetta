# RADIUS and TACACS+ endpoints

Use this profile to compare non-secret endpoint and server-group configuration. Rosetta preserves explicit settings and ordered group members. It rejects key material, including placeholders. Handle shared secrets outside the candidate. A successful round trip cannot establish authorization, reachability or a recovery path.

The [method-list profile](aaa-method-lists.md) covers login, EXEC authorization, Catalyst wired RADIUS lists and selected Cisco [command authorization and accounting](aaa-method-lists.md#privilege-levels-and-accounting). Review line bindings and effective authorization separately. Review the [deployment checks](../inventory/qualification.md) before using any fragment.

## Supported profile coverage

| Profile | Modeled settings | Review before use |
| --- | --- | --- |
| Classic IOS | Named IPv4 RADIUS hosts, authentication and accounting ports, ordered RADIUS or TACACS+ groups, wired dot1x authentication, network authorization and start-stop accounting lists | Wired authentication and network authorization require the default `group radius` list. An address in a TACACS+ group needs an external host definition. Explicit global host commands outside this profile are rejected. |
| Autonomous IOS XE | Classic group subset plus named IPv4 and IPv6 TACACS+ hosts, TCP port, timeout, single connection and ordered named references, wired dot1x authentication, network authorization and start-stop accounting lists | Wired CLI can represent named lists and named RADIUS groups, but the device check flags non-default bindings or non-`group radius` methods for release review. Persistent connection support depends on the platform, release and peer. |
| Controller-managed IOS XE | Named IPv4 TACACS+ hosts, inline or submode syntax and ordered group-private IPv4 or IPv6 hosts with optional TCP port and timeout | Check Manager template ownership, preview and target release. A private member cannot supply a global method. |
| NX-OS | Explicit TACACS+ activation, per-host port and timeout, RADIUS ports, ordered groups and group VRF | Review feature activation, management VRF and the target's implicit fallback behavior. |
| IOS XR | Global RADIUS references, private members, group VRFs, timeout and retransmit overrides, and TACACS+ hosts and groups | Verify the product release, private setting inheritance and peer reachability. |
| EOS | Address, VRF and port identity, timeout, TACACS+ single connection and ordered group membership | Define the referenced host first. Match the VRF and port selection at both levels. |
| SONiC | Selected `RADIUS_SERVER` and `TACPLUS_SERVER` CONFIG_DB fields for ports, timeout, retransmit, priority and VRF | Service behavior and daemon configuration need separate checks. |
| VyOS | RADIUS IPv4 and IPv6 hosts, priority and timeout, TACACS+ IPv4 hosts and global timeout, server disable, ports, request sources, VRFs and security mode | Choose a single backend and supply a separate key for each configured endpoint, including disabled endpoints. |

## Endpoint identity and order

Wired Catalyst lists may reference a configured RADIUS group, including a
named group on IOS XE. The reference check confirms the default dot1x
authentication list exists for the same IOS or IOS XE profile as each modeled
802.1X interface. It does not establish a switchport binding, server
reachability, credential validity or live authentication. Review the
[method-list constraints](aaa-method-lists.md#wired-catalyst-aaa) and
[802.1X interface profile](dot1x.md) with the target release. In particular,
the Catalyst 9300 IOS XE 17.17 wired guide specifies default RADIUS use for
authenticator operation even though the command reference includes named
lists and groups.

The [YANG model](../opennv_rosetta/yang/opennv-rosetta.yang) keeps the simple `server` and `group` lists and adds four profile-specific containers. The [device check](device-check.md) flags external credentials and management-access review. An overlay cannot silently replace existing servers or reorder a group.

- `xe-tacacs` keeps a named endpoint distinct from its group references. The autonomous profile requires a preceding declaration. Managed `server-private` members are keyed inside each group. The same address can use different ports in different groups. The two XE profiles are not interchangeable.
- `eos-endpoints` preserves position and identity when address alone cannot select the service. For matching only, an omitted TCP port selects 49 and omitted RADIUS ports select 1812 and 1813. The renderer leaves omitted values implicit. A port mismatch, conflicting duplicate or undefined member fails validation.
- `xr-radius` keys each global and private member by its position, with a separate scope for each member. Only global hosts can satisfy global references. Matching uses XR defaults 1645 and 1646 when a port is omitted. A zero port explicitly disables the corresponding service. Group-private fields remain unset when omitted. The model does not infer inherited timeout, retransmit or key settings.
- `vyos-login` keeps global controls separate from per-server leaves. It preserves explicit `mandatory` and `optional` modes and leaves missing modes unset. Security mode governs a rejection. A timeout may have a different outcome.

On NX-OS, `feature tacacs+` is retained only when provided and appears before server declarations on output. Separate port and timeout commands for one address merge into a single endpoint and render as separate lines. Duplicate settings fail. Missing activation raises a review issue. Rosetta limits the NX-OS host timeout to 60 seconds in this profile.

The pinned VyOS commit checks require one to eight active servers in the selected backend. The active RADIUS timeout sum must be at most 50 seconds, using two seconds when omitted. The model accepts individual timeouts from 1 through 240 and RADIUS priorities from 1 through 255. The device check flags invalid combinations and looks for the configured source on an interface in the selected VRF. Each address family may have one RADIUS request source. TACACS+ requires IPv4. A fragment can retain a disabled endpoint without satisfying the device checks.

The [autonomous XE probe](../lab/c8000v/README.md#aaa-endpoint-only-probe) found that a fresh guest rejected declarations without a preceding AAA activation step. The device check flags an unverified prerequisite when an autonomous XE fragment omits `aaa new-model` for these settings. Review the running configuration and recovery access. Translation never synthesizes this command.

### Migrating IOS XR RADIUS candidates

Reparse the original IOS XR configuration before editing a saved address-only RADIUS group. Earlier JSON could conflate a reference to a global host with a private endpoint. A matching IP address cannot recover that distinction. The current renderer refuses ambiguous groups. Verify the new scope, authentication and accounting ports, local overrides, VRF and sequence against the source before comparing results.

## Reproduce the observations

Run each [isolated guest](../lab/README.md) separately, with the lab slot empty between runs. The [replay tests](../tests/opennv/test_aaa_readbacks.py) use only the non-secret records. No real authentication service, accounting exchange, reject or timeout behavior was tested.

| Guest | Scope | Evidence |
| --- | --- | --- |
| Catalyst 8000V 17.18.5 | With no `aaa new-model` step, all six declarations were rejected. The first attempt stopped at preflight. | [Initial trial](../fixtures/captures/iosxe/c8000v-aaa/trial-1.json), [retry](../fixtures/captures/iosxe/c8000v-aaa/trial-2.json) and [scoped outcomes](../fixtures/captures/iosxe/c8000v-aaa/readback.txt) |
| Catalyst 8000V 17.18.5 with explicit `aaa new-model` | Fresh boot, same four named hosts and two ordered groups. All 26 command steps accepted and all 20 expected lines matched, with the prerequisite confirmed separately. | [Trial 3](../fixtures/captures/iosxe/c8000v-aaa/trial-3.json), [scoped results](../fixtures/captures/iosxe/c8000v-aaa/model-readback.txt) |
| cEOSarm Lab 4.35.8M | Six scoped reads include two TACACS+ entries at one address, a persistent connection and ordered groups with explicit and omitted ports | [Command plan](../lab/eos/campaign/aaa-v1.json) and [captured results](../fixtures/captures/eos/aaa/trial-1.json) |
| VyOS 2026.12.24 rolling | One active and one disabled TACACS+ endpoint with a global timeout, mandatory mode and Ethernet source | [Seven observed settings](../fixtures/captures/vyos/aaa/running-readback.set) |
| VyOS 2026.12.24 rolling | Two RADIUS endpoints with distinct address families, sources, priorities, timeouts and ports | [Eleven observed settings](../fixtures/captures/vyos/aaa-radius/running-readback.set) |

Only the displayed settings are in scope. The VyOS guest used temporary key material that is absent from the fixtures and from the typed model. Review [the lab controls](../lab/vyos/aaa/README.md) before reproduction.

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
- [VyOS Login and User Management](https://docs.vyos.io/en/rolling/configuration/system/login.html) documents login configuration. Check timeout scope against the pinned schema below. The documented `key` leaf is intentionally excluded here.
- [SONiC RADIUS configuration](https://github.com/sonic-net/SONiC/blob/master/doc/aaa/radius_authentication.md) and [SONiC TACACS+ authentication](https://github.com/sonic-net/SONiC/blob/master/doc/aaa/TACACS%2B%20Authentication.md) describe the protocols and operational scope. Field spellings and type bounds are checked against the pinned [RADIUS YANG model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-radius.yang) and [TACACS+ YANG model](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-system-tacacs.yang).

These references establish the specific command and schema shapes used here. Check the target model, software release, management VRF, server reachability, and authentication fallback design before deployment.

## Named RADIUS groups on IOS and autonomous IOS XE

The [IOS examples](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_cts/configuration/15-sy/sec-cts-15-sy-book.pdf#page=120) and [Catalyst IOS XE guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/sec-crypto/radius/radius-configuration-guide/radius.html) reference a named RADIUS endpoint with `server name` inside the group. Define endpoints before referring to them. The [regression tests](../tests/opennv/test_radius_group_names.py) exercise explicit group order and missing declarations.

Use the `radius-group-two-named-members-ordered` cases in the [IOS](../fixtures/research/ios.json) and [autonomous XE](../fixtures/research/iosxe.json) collections to compare the definition order with the configured group order. Keep those orders independent. The ordered `member` list stores all references. The `named-member` subset records exactly which ones used the explicit `name` keyword. These fragments omit key material, method lists and line activation. Check authorization and recovery access separately before changing a login path.

## Migrating IOS XR RADIUS examples

The earlier address-only representation could conflate a private member with the global host at the same address. Reparse the original configuration to obtain `aaa-servers/xr-radius`. A stored group record without scope is ambiguous and the XR renderer rejects it. The [updated baseline](../fixtures/baseline/iosxr.json) for `iosxr-radius-server-group` preserves the original native commands and records two independent entries. The [scope tests](../tests/opennv/test_xr_radius_scope.py) include shared global references, overlapping private services, zero ports and negative cases.

These are ASR 9000 documentation cases. XRv behavior and hardware remain unverified. See [XR 7.11 RADIUS host identity](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/711x/system-security/configuration/guide/b-system-security-cg-asr9000-711x/configuring-aaa-services.html), [XR 24.x group definitions](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/24xx/system-security/configuration/guide/b-system-security-cg-asr9000-24xx/configuring-aaa-services.html) and the [XR server and server-private commands](https://www.cisco.com/c/en/us/td/docs/routers/asr9000/software/security/command/reference/b-system-security-cr-asr9k/b-system-security-cr-71x-asr9k_chapter_01.html).

## Release-specific sources

- The [Catalyst 9300 IOS XE 17.18.x command reference](https://www.cisco.com/c/en/us/td/docs/switches/lan/catalyst9300/software/release/17-18/command_reference/b_1718_9300_cr.pdf#page=2025) and [TACACS+ IPv6 guide](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/sec_usr_aaa/configuration/xe-3se/3650/sec-usr-aaa-xe-3se-3650-book/ip6-tacacs.html) cover named endpoints and autonomous IPv6 syntax.
- The [Catalyst SD-WAN qualified AAA commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-aaa-commands.html) describe named IPv4 and group-private forms. Check the 17.10.1a history for port and timeout keywords. Combined fragments in [managed research cases](../fixtures/research/iosxe_sdwan.json) still require a Manager preview.
- [Nexus 9000 NX-OS 10.6(x) TACACS+](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/security/cisco-nexus-9000-series-nx-os-security-configuration-guide-release-106x/m-configuring-tacacs.html) documents feature activation, per-host controls and ordered groups.
- The VyOS [login schema](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/system_login.xml.in#L261-L325), [RADIUS definition](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/radius-server-ipv4-ipv6.xml.i), [timeout](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/radius-timeout.xml.i), [priority](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/radius-priority.xml.i) and [commit validation](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/src/conf_mode/system_login.py#L160-L221) pin the assumptions for this release.
