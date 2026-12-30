# Telemetry and gNMI

The `telemetry` projection covers a deliberately bounded set of persistent telemetry service configurations for IOS XE, IOS XR, NX-OS, and EOS. It models configured dial-out subscriptions and the small gNMI service forms represented in the repository’s examples. It does not configure a collector, trust material, users, authentication, or live subscription requests from a client.

## IOS XE

IOS XE 17.15 model-driven telemetry uses a numeric subscription ID, YANG Push stream, XPath filter, source address, periodic interval in centiseconds, kvGPB or TDL encoding, and one gRPC-TCP receiver. The [IOS XE command reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/1718/b_1718_programmability_cr/m_17_18_prog_cr.html) gives a range of 100 through 4,294,967,295. The [telemetry guide](https://www.cisco.com/c/en/us/td/docs/switches/lan/c9000/prog/mdt/model-driven-telemetry.html) defines the units. For example, `update-policy periodic 10000` requests a 100-second period. The `gnxi server` command is kept as a separate gNMI server-enable setting. Confirm the image and platform support, valid YANG paths, receiver reachability, and transport security before using a configuration operationally. [Cisco IOS XE 17.15 Model-Driven Telemetry](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/configuration/1715/b_1715_programmability_cg/model-driven-telemetry.html), [Cisco IOS XE 17.15 Programmability Command Reference](https://www.cisco.com/c/en/us/td/docs/ios-xml/ios/prog/command/1715/b_1715_programmability_cr.pdf#page=47)

## IOS XR

IOS XR models named gRPC gNMI server records separately from model-driven telemetry destination groups, sensor groups, and subscriptions. Sensor and destination references must resolve within the candidate. A sample interval of zero records an event-driven subscription. Nonzero values represent periodic cadence in milliseconds. A configured destination source interface must use the destination’s VRF when one is configured. gRPC dial-out enables TLS by default in supported releases; validate certificates and collector compatibility. The cited NCS 5500 7.10 guide and Cisco 8000 gRPC guide describe different platform and release paths, so do not transfer their support assumptions across hardware. [Cisco NCS 5500 IOS XR 7.10 Telemetry Guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/710x/configuration/guide/b-telemetry-cg-ncs5500-710x/dial-out-telemetry-session-from-router-to-destination.html), [Cisco 8000 IOS XR gRPC Fundamentals and Authentication](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/programmability/b-programmability-configuration-guide-cisco8000/m-grpc-fundamentals-and-authentication_2.html)

### Global gRPC authentication

The [NCS 5500 IOS XR 7.11.x guide](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/711x/configuration/guide/b-programmability-cg-ncs5500-711x/use-grpc-protocol-to-define-network-operations-with-data-models.html) shows global `grpc` with `port 0`, `tls-mutual` and `certificate-authentication`. The [offline candidates](../fixtures/research/iosxr.json) preserve port omission, explicit zero, a dedicated port, mutual TLS, certificate-based authentication and `tlsv1-disable` separately. A zero does not establish which port is listening. Verify the actual listener, management reachability, certificate trust, authorization policy, identity mapping and supported protocol versions in an isolated lab.

Rosetta requires explicit mutual TLS when certificate authentication is requested. This subset excludes mixed global and named listener settings. For a candidate with a transaction boundary use `parse_xr_session`. Translation of the global agent never adds a commit. The [regressions](../tests/opennv/test_xr_management_and_mirror.py) reject unknown agent settings and invalid, duplicated or unqualified commands.

## NX-OS

NX-OS 10.7 has separate gNMI dial-in agent features and dial-out telemetry configuration. `feature openconfig` requires `feature grpc`. Telemetry subscriptions require the telemetry feature plus referenced destination and sensor groups. The typed subset supports numeric group IDs, IPv4 destinations, YANG sensor paths, and a single sample interval per subscription. It also models the documented gNMI concurrent-call limit of 1 through 16 per VRF. Validate exact platform support and collector encoding. [Cisco Nexus 9000 NX-OS 10.7 Telemetry](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html), [Cisco Nexus 9000 NX-OS 10.7 gNMI](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/m-gnmi.html)

## EOS

Rosetta keeps the gNMI API settings separate from each named gRPC listener. A transport can specify a port, VRF, IPv4 access list, SSL profile, request authorization and administrative state. An explicit `provider eos-native` applies to the API. An omitted provider is left unspecified. The older API-level `no shutdown` example returned a diagnostic on this build. A transport-level `no shutdown` is a different command.

The [Arista provider guide](https://aristanetworks.github.io/openmgmt/configuration/openconfig/) explains how to choose between OpenConfig and EOS native paths. Use separate requests for the two origins. The CLI command uses a hyphen in `eos-native` and the native request origin uses an underscore in `eos_native`. Check access, TLS and the requested paths before deploying a listener.

### What the switch reported

On cEOSarm 4.35.8M a local [gNMI client](../lab/eos/telemetry/client/main.go) watched the description on Loopback110. The [saved configuration](../fixtures/captures/eos/telemetry/provider.cfg) includes a named listener on port 16030 and the explicit provider. Two reads confirmed the setting at each step. The service reported disabled on the first provider read and enabled on the second.

| Check | Observed result |
|---|---|
| OpenConfig `config/description`, ON_CHANGE | One connection reported `ROSETTA-INITIAL`, then `ROSETTA-CHANGED`, then the original value after rollback. |
| OpenConfig `state/description`, ON_CHANGE | Synchronization failed the client's initial value check. |
| OpenConfig `config/description`, SAMPLE | The client received the initial value. It did not confirm two later timestamps within 85 seconds at a requested five-second interval. |

These are [results for one local client](../fixtures/captures/eos/telemetry/observations.json) following the [gNMI subscription protocol](https://www.openconfig.net/docs/gnmi/gnmi-specification/). The switch was isolated from the network. It used a temporary operator account and a cleartext listener for this test only. Remote access, TLS, native data paths and traffic forwarding remain unverified. [Reproduction steps](../lab/eos/README.md)

The parser rejects duplicate or unsupported fields, unsafe path strings, unresolved group references, cross-profile rendering, and malformed numeric values. These typed checks validate configuration shape and renderer preservation. They do not establish that a device image implements a particular YANG path or that a streaming session can be established.

## Scope and transaction checks

Named IOS XR gNMI service, port and VRF settings belong directly to the named server. An explicit final commit is retained only when present in the modeled telemetry input. Check the [server hierarchy](https://www.cisco.com/c/en/us/td/docs/iosxr/ncs5500/programmability/26xx/configuration/guide/b-programmability-cg-ncs5500-26xx.pdf#page=65) for the target release. The reference checker requires a declared telemetry source interface in a complete configuration. Confirm the [VRF and route to the receiver](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/telemetry/configuration-guide/telemetry-cg-8000/dial-out-telemetry-session-from-router-to-destination/dial-out-usecase-monitor-cpu-utlization.html) separately.

For [NX-OS 10.7](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/107x/programmability/cisco-nexus-9000-series-nx-os-programmability-guide-107x/chapter-3.html), the DME examples compare a zero interval for event delivery and a 15,000 ms polling interval. The parser accepts simple DME paths rooted at `sys/`. Zero for a YANG source remains outside this subset. Rendering uses the documented `data-source` spelling for both forms. `check-device` requires review of the trust, authentication and access configuration even when a readback matches.
