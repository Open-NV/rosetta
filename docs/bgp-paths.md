# BGP path selection

The [dual-stack Catalyst example](iosxe-routing.md) combines two distinct
path counts with templates and redistribution. Additional tests separate
family-wide selection from [individual peer controls](../tests/opennv/test_iosxe_add_paths.py).

These controls change different stages of route processing. Selecting additional
paths, negotiating their advertisement and installing multiple forwarding paths
are independent. An offline round trip cannot establish a selected route or
traffic distribution.

| Profile | Scope represented | Checks still required |
|---|---|---|
| [IOS](https://www.cisco.com/c/en/us/td/docs/ios/iproute_bgp/command/reference/irg_book/irg_bgp1.html) | Process-wide MED comparison, deterministic MED, missing MED as worst. Global IPv4 neighbor route maps can set local preference through a policy. | Route import direction, effective policy and competing paths |
| [Autonomous IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html) | The same MED controls, IPv4 and IPv6 unicast Add-Path send and receive settings and selection by all, best two or three, group-best or a combination | Verify negotiated capabilities and per-neighbor advertisements |
| [Managed IOS XE](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-bgp-commands.html) | Qualified BGP process CLI for the MED controls, AS-path multipath relaxation and router-ID comparison | Manager and device version, template ownership, generated preview, attachment and readback |
| [NX-OS](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) | Unicast family limits for external and internal paths. This profile limits both to 1–8. | Feature activation, forwarding mode, hardware limits and RIB to FIB programming |
| [IOS XR](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/bgp/cumulative/command/reference/b-bgp-cr-cisco8000/m-bgp-commands-8k.html) | Unicast family send, receive and route-policy selection | Actual policy contents, capability negotiation and any reset requirement |
| [EOS](https://www.arista.com/en/um-eos/eos-border-gateway-protocol-bgp) | Individual neighbor weight from 1–65535, AS-path relaxation and process multipath with optional ECMP count | ASIC-specific group width. Rosetta caps counts at 32 and checks paths do not exceed the supplied ECMP limit. |
| [SONiC](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-bgp-global.yang) | Four MED flags in the default BGP_GLOBALS row | The [VS capture](../fixtures/captures/sonic/campaigns/sonic-services-37/sonic-bgp-med-selection.json) verifies storage of two flags. Rendering into FRR and route selection remain unverified. |
| [VyOS](https://docs.vyos.io/en/rolling/configuration/protocols/bgp.html) | BGP maximum paths from 1–256 independently for internal and external peers in IPv4 and IPv6 unicast | Equal-cost routes and kernel installation |

The process container is `routing/bgp/config/path-selection`. The unicast list
uses `routing/bgp/afi-safi/path-selection`. Weight is a neighbor control.
Each carries the native profile. Explicit SONiC string values `"false"` and
`"true"` are distinct from an omitted field. The CLI profiles accept only
the affirmative commands listed above. Mixing profiles, moving settings
between scopes or merging conflicting selections fails.

The [test suite](../tests/opennv/test_bgp_path_selection.py) exercises the
source-linked cases, negative limits and cross-profile failures. One saved
XR case references a policy outside the example. Reference validation reports
`bgp-add-path-policy` until a matching policy is supplied. Resolving its name
alone cannot verify the policy actions.

## Autonomous XE advertisement review

The [Cisco IOS XE 17.x guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/ip-routing/b-ip-routing/m_irg-additional-paths.html)
shows a neighbor requesting the best three paths when the family selects
group-best and all. Cisco describes a fallback to the single best path in
that example. The model preserves both declarations so a readback can
still be compared with the intended configuration.

| Additional review flag | What to check on that peer and family |
| --- | --- |
| `iosxe-add-path-advertisement-outside-selection` | Select each requested method explicitly. The all method covers distinct next hops. Group-best and best N need their own selections. An advertised count above the selected count also raises this flag. |
| `iosxe-add-path-peer-capability-override` | A peer has explicit send or receive settings that differ from the family settings. The peer settings take precedence. Confirm both directions. |
| `iosxe-add-path-advertisement-without-explicit-send` | An advertisement policy exists without a matching send capability in the explicit peer or inherited family settings. Inspect the effective peer configuration, including any external templates. |

The [offline matrix](../tools/add_path_matrix.py) checks these flags for every
combination it generates. Even with matching settings, confirm negotiated
capabilities, advertised path IDs and withdrawals on both ends.
