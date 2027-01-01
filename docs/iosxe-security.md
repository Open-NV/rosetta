# Checking a Cisco firewall and VPN configuration

A firewall can shut off the management path as soon as an interface joins a zone. Use this example in an isolated lab with console access only.

## Virtual router result

The [Catalyst 8000V 17.18.05 trial](../fixtures/captures/iosxe/c8000v-security/trial-1/provenance.json) finished with **zero confirmed security settings**. Both Ethernet headers were already present. The guest rejected all six firewall section headers and all five IKEv2 and IPsec section headers as invalid input. The [recorded outcomes](../fixtures/captures/iosxe/c8000v-security/trial-1/projection.txt) show why the other 29 commands were skipped. No interface joined a zone and no peer or credential was configured.

The filtered version check did not identify the active software packages. A [separate boot](../lab/c8000v/README.md#check-the-reported-software-levels) reported no licenses in use twice. Neither reading identified the active and next packages. We cannot attribute the earlier command failures to licensing. Cisco describes a minimal default feature set in its [Google Cloud deployment guide](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/GCP/c8000v-deployment-guide-for-google-cloud-platform/deploying-cisco-catalyst-8000v-instance.html). That guide cannot establish which package was running here or explain a rejection. Before another test, confirm the target release, current boot package and access to the security features. Repeating this exact setup would add little evidence.

## One configuration, two checks

The [42-command plan](../lab/c8000v/security.psv) tests two questions on autonomous IOS XE.

1. Can the router assign two Ethernet ports to different security zones, keep the policy in order and record which drops should be logged?
2. Can it keep the IKEv2 settings and the IPsec transform and profile? An [earlier experiment](../fixtures/captures/iosxe/c8000v-trial-15/result.json) stopped when the router rejected the first proposal. This plan checks the independent sections even if that command fails again.

The [complete example](../fixtures/devices/iosxe-security/candidate.cfg) gives the intended settings. It contains no credential, certificate or key. An authentication method alone cannot bring up a VPN. The test has no live peer, traffic generator or log receiver.

## What we can check from files

Rosetta parses the example into the [expected model](../fixtures/devices/iosxe-security/model.json) and writes the configuration back. [The regression test](../tests/opennv/test_iosxe_security_device.py) removes every line or section in turn and checks [27 individual changes](../fixtures/devices/iosxe-security/changes.json). Examples include reversed policy direction, an interface in the wrong zone, a missing logging flag and a reference to the wrong VPN profile.

- [Zone policies](cisco-zones.md) keep the order of matches and rules. Inspect HTTP, pass DNS and log dropped traffic in the remaining classes. Verify return traffic separately for each permitted application.
- [IKEv2 and IPsec](ipsec-policy.md) use separate proposals, policies, identities and transforms. The [IOS XE guide](https://www.cisco.com/c/en/us/td/docs/routers/ios/config/17-x/sec-vpn/b-security-vpn/m_sec-ipsec-virt-tunnl-0.html) describes the separate step that binds an IPsec profile to a tunnel. This experiment leaves the profiles unbound.

## How to interpret a run

The [runner](../lab/c8000v/README.md#firewall-and-vpn-settings) checks the [reported package columns](https://www.cisco.com/c/en/us/td/docs/routers/C8000V/configure-licenses-throughput-c8000v.html) twice. It records only recognized labels for the current and next boot. The value `unknown` means the output did not identify a recognized label. It does not mean the device lacks a license. The experiment never sets a boot level, registers the device or changes its entitlements.

A rejection prevents the runner from submitting children under the wrong parent. It also skips dependent settings. For example, a failed policy attachment prevents both interface memberships. After the configuration attempt we compare two complete responses. Only a new line that appears in the expected section both times counts. A command absent from both responses might be a default. Unstable output remains a separate result.

Before any pilot, test both traffic directions, log delivery, peer authentication, tunnel startup and recovery after loss of the peer. Check a restart and undo the change while monitoring the original traffic.
