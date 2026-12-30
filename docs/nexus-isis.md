# IS-IS on NX-OS and EOS

## Configuration model

The [NX-OS 10.7 guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) describes feature activation, process settings and interface commands. Rosetta requires `feature isis`, a process NET and explicit IPv4 unicast in the NX-OS subset. IPv6 unicast may also be enabled. Interface activation retains `ip router isis` and `ipv6 router isis` independently, including both orders on a dual-stack port. Verify the platform, license and software release before using the [NX-OS examples](../fixtures/research/nxos.json). They have offline coverage.

The additive NX-OS examples covered here include `maximum-paths 4` within a complete process and `isis metric 120 level-2` under an explicitly activated Ethernet interface. The research fragments `nxos-isis-level-instance`, `nxos-isis-interface-attach`, `nxos-isis-ecmp-path-limit` and `nxos-isis-interface-metric` still lack, respectively, explicit IPv4 family, process NET, process NET, and interface activation. Those declarations are not inferred. `nxos-isis-overload-bit` remains rejected because its bare `set-overload-bit` omits a supported mode; the [Cisco Nexus 9000 10.5 command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_s_cmds.html) specifies `always` or `on-startup` forms.

The typed NX-OS process subset accepts `maximum-paths` from 1 through 64; Cisco documents a default of 8. Cisco separately documents a maximum of 16 ECMP paths supported in the IS-IS route table and unicast RIB, so the configured limit does not guarantee that many installed paths on a particular platform. Overload controls support `always`, startup timers from 5 through 86400 seconds, and startup `wait-for bgp` with a decimal 32-bit AS number from 1 through 4294967295. Optional overload suppression supports bare `suppress` (stored as `all`), `suppress interlevel`, or `suppress external`. The BGP wait is only modeled with `on-startup`, and it cannot coexist with the timer form. See the same [Cisco guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/m-n9k-configuring-is-is-101x.html) for command grammar and supported path count, and Cisco's [NX-OS BGP guide](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/configuration/unicast-routing-configuration/cisco-nexus-9000-series-nx-os-unicast-routing-configuration-guide/configuring-bgp.html) for 16-bit and 32-bit AS number forms. This subset accepts plain decimal ASNs only.

The [EOS IS-IS guide](https://www.arista.com/en/um-eos/eos-is-is) documents process address families, passive Ethernet interfaces, metrics and overload settings. Both profiles model manual overload and an explicit startup interval. NX-OS accepts 5 through 86400 seconds in this profile. For EOS the model uses positive 32-bit seconds. Confirm the permitted range on the release in use.

## Nexus Ethernet adjacencies

The [NX-OS research cases](../fixtures/research/nxos.json) use the 10.7
guide above. Apply these settings to an Ethernet interface after its
IS-IS activation. The [variation tests](../tests/opennv/test_nxos_isis_variations.py)
check the boundaries and scope. These are offline models without a local
Nexus adjacency or traffic result.

| Interface command | Value | Scope |
| --- | --- | --- |
| `isis hello-interval` | 1–65535 seconds | Common or per level |
| `isis hello-multiplier` | 3–1000 | Common or per level |
| `isis csnp-interval` | 1–65535 seconds | Common or per level |
| `isis lsp-interval` | 10–65535 milliseconds | Interface |
| `isis hello-padding` | Full MTU padding | Interface |
| `no isis hello-padding` | Transient padding | Interface |

Keep the common value and overrides as separate leaves. A duplicate at the
same level is an error. Check actual hold times, flooding and MTU behavior
with a peer. Extreme timer values are test inputs.

The Hello authentication example binds an authentication type and a named
keychain to the same level. It contains no keys. The 10.7 guide shows
a shorter keychain example than its syntax table. Rosetta uses the
level-qualified form in the [command reference](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/105x/command-reference/config/b_n9k_config_commands_1051/m_i_cmds.html).
The keychain remains an unresolved external dependency. These interface
checks say nothing about router-level LSP authentication.

## What cEOS stored

**Check activation after removing passive mode.** In a [cEOSarm 4.35.8M
trial](../fixtures/captures/eos/isis/passive/trial-5/observations.json),
`no passive ethernet 1` under the router removed `isis enable EOS-ISIS-LAB`
from both selected Ethernet1 readbacks. The metric and point-to-point
network type remained. The [replay](../tests/opennv/test_eos_isis_passive_capture.py)
rejects an equivalence claim for those orphaned commands. Treat the two
positive spellings as equivalent only for the tested active attachment.
Do not assume their removal commands have the same effect. See the
[trial sequence](../lab/eos/isis/passive/) before planning a rollback.
In [trial six](../fixtures/captures/eos/isis/passive/trial-6/observations.json),
clearing passive mode with `no isis passive` under Ethernet1 preserved
activation and restored adjacency after each of the two positive forms.

[Trial 5](../fixtures/captures/eos/flowspec/trial-5.json) on cEOSarm-lab 4.35.8M matched the NET, IPv4 and IPv6 families, the 90-second startup timer, and an enabled, passive Ethernet1 with metric 45. The process accepted `passive ethernet 2`, but that line was absent under the router. [Trial 6](../fixtures/captures/eos/flowspec/trial-6.json) confirmed the same input appears as `isis passive` under Ethernet2.

Rosetta maps both forms to the same state. On an explicitly activated port, the passive flag belongs to its IS-IS attachment. An unattached port retains `eos-isis-passive` without adding `isis enable`. Duplicate settings and conflicting process ownership fail validation. The [regression tests](../tests/opennv/test_nexus_isis.py) cover both cases.

The [combined candidate](../fixtures/captures/eos/flowspec/trial-6-candidate.cfg) groups the input commands by parent. The [scoped readback](../fixtures/captures/eos/flowspec/trial-6-scoped.cfg) consolidates only lines matched in the individual allowlists. Neither file is a complete running configuration. Replay compares every observed command path and the [expected model](../fixtures/captures/eos/flowspec/trial-6-expected.json). See [FlowSpec and BGP monitoring](flowspec.md) for reproduction. Adjacency formation, route installation, overload timing after reboot and actual diversion of transit traffic still need operational tests.

## EOS point-to-point Ethernet

Use `bash lab/eos/run.sh isis-peer` with the [local EOS runner](../lab/eos/README.md). The [fixed plan](../lab/eos/campaign/isis-peer-v1.json) creates one routed Ethernet link and one Level 2 IPv4 process. Combine the two readback sections before parsing the complete candidate. The link fragment depends on the process NET and address family.

The [first trial](../fixtures/captures/eos/isis/trial-1.json) matched the configuration. The plain text neighbor check could not identify the initial table. No adjacency credit comes from that run. In the [second trial](../fixtures/captures/eos/isis/trial-2.json) the [neighbor report](../fixtures/captures/eos/isis/neighbor-2.json) binds the sanitized readback and the isolated worker by SHA-256. The worker responds only to the configured synthetic system on a private veth. It sends no LSPs.

The worker saw the [RFC 5303](https://www.rfc-editor.org/rfc/rfc5303.html) handshake move from Down to Up. The [EOS neighbor query](https://www.arista.com/en/um-eos/eos-is-is) independently showed no peer initially, the neighbor Up, Up two seconds into silence, and absent after a further nine seconds. The advertised hold time was nine seconds. The peer verified carrier and its address at the start and end of silence. Sampling does not measure exact expiry or exclude a brief intermediate link flap. SPF, route installation and forwarding remain untested by this trial.

## EOS multi-topology Ethernet settings

The EOS extension accepts `multi-topology` under a declared router address family, the interface `isis ipv6 metric` command, and per-interface `isis multi-topology address-family ipv4|ipv6 unicast`. The global multi-topology setting must be present before interface selections or IPv6 metrics validate. Metric and topology selections stay attached to an explicitly activated IS-IS interface. Router passive settings use the documented `passive ethernet N[/N[/N]]` form and render as interface `isis passive` without inferring IS-IS activation; `passive-interface ethernet ...` is rejected.

Example with separate dual-stack Ethernet ports:

```text
router isis CORE
 net 49.0001.0000.0000.0003.00
 address-family ipv4 unicast
 address-family ipv6 unicast
  multi-topology
interface Ethernet5
 isis enable CORE
 isis metric 30
 isis multi-topology address-family ipv4 unicast
interface Ethernet6
 isis enable CORE
 isis ipv6 metric 70
 isis multi-topology address-family ipv6 unicast
```

Arista's [EOS 4.37.1F IS-IS guide](https://www.arista.com/en/um-eos/eos-is-is) documents global multi-topology in router address-family mode and the interface commands. It says per-interface selection applies to an interface with both IPv4 and IPv6 addresses, and requires the selected family to be globally enabled and configured on that interface. Rosetta checks the shared interface address model for this dual-stack condition. Explicit NET, address-family, and interface activation remain required. The typed model covers syntax and relationships; it does not establish adjacency, route installation, or support outside the cited EOS manual.

The [cEOSarm-lab 4.35.8M trial](../fixtures/captures/eos/isis-mt/trial-1.json) matched all 32 lines across five checks. The [combined readback](../fixtures/captures/eos/isis-mt/combined-scoped.cfg) shares one process header between the two address families. It retains separate IPv4 and IPv6 metrics on three dual-stack interfaces with IPv4-only, IPv6-only and implicit selection. Four fragments require that surrounding context to translate. No IS-IS peer was present.

The [EOS IS-IS manual](https://www.arista.com/en/um-eos/eos-is-is) uses `passive loopback 0`, `passive vlan 301` and `passive port-channel 12` for individual logical ports in router mode. Rosetta checks their interface declarations. It preserves the distinction between an Ethernet port marked passive and an active IS-IS binding. The IOS spelling `passive-interface Loopback0` now fails the EOS parser. Interface ranges and lists still need separate qualification.

Several original EOS research fragments remain incomplete or unverified. `eos-isis-sr-mpls` lacks its NET and address-family context, `eos-isis-ti-lfa-link-protection` lacks a NET, `eos-isis-ipv6-multitopology` lacks process and interface activation, and `eos-isis-metric-interface` lacks process and interface activation. `eos-isis-passive-interface` uses `passive-interface ethernet 4`, while the cited EOS guide documents router-level `passive ethernet 4`; the unsupported spelling stays rejected. The complete cEOS campaign supplies the missing context explicitly, and its separate captured command groups should be consolidated under one process header before parsing.

The new offline regression cases are in [test_isis_variants.py](../tests/opennv/test_isis_variants.py). The cEOS 4.35.8M evidence trial is [isis-mt trial 1](../fixtures/captures/eos/isis-mt/trial-1.json); its interface evidence includes global IPv6 multi-topology, IPv6 metrics, and both per-interface family selectors. Tests also check that full process settings are accepted when interface stanzas occur first, while incomplete interface-only fragments still fail closed.
