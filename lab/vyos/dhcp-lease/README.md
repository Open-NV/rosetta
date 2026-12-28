# VyOS DHCPv4 lease probe

Run `bash lab/vyos/run.sh dhcp-lease` from the repository root with the lab slot free. See [the marker and failure rules](integration.md).

The probe runs in a signed VyOS live ISO with one emulated CPU and no container network. VyOS bridges its sole guest Ethernet port `eth0` into `br192`. The script creates one veth pair inside the guest, moves the client end into a new network namespace, and binds a small Python DHCPv4 client to that end. The client performs DISCOVER, OFFER, REQUEST, ACK, then the probe installs the acknowledged address and default route in that namespace and reads them back. It removes the veth and namespace before a passing marker is emitted.

All candidate addresses are documentation ranges. The DNS address is only read from DHCP option 6. It is not configured or queried. The RPKI endpoint lines are carried through the same candidate as separate configuration coverage and have no reachable peer. This probe makes no RPKI connectivity, DNS service, physical network, or DHCP client auto-configuration claim.

## Candidate

The fixed candidate is embedded in `probe.py`. It configures bridge `br192` at `192.0.2.1/24`, DHCP pool `192.0.2.100` through `.150`, default router `.1`, DNS option `192.0.2.53`, and a 3600 second lease. It also includes two documentation-only RPKI cache endpoints. The DHCP syntax follows the current VyOS DHCP server guide, including subnet options, dynamic range, and lease. [VyOS DHCP server](https://docs.vyos.io/en/rolling/configuration/service/dhcp-server.html)

The exchange is the four-message DHCPv4 flow in RFC 2131. [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html)

## Safe output contract

A successful run prints only a fixed readback quote-mask marker and this ordered result shape:

```text
ROSETTA_DHCP status=PASS offer=1 ack=1 address_in_pool=1 subnet_mask=1 router_option=1 dns_option=1 lease_option=3600 client_address=1 client_default_route=1 cleanup=1
```

Failures use `ROSETTA_DHCP status=FAIL reason=<fixed-enum>`. No packet, assigned address, MAC, interface identifier, command output, or lease file is printed. Child DHCP details exist only in guest `/run` memory-backed runtime storage and are removed on exit.

The `report.py` decoder expects the Expect integration to supply a private `progress` file with probe SHA-256 and ordered stages `login`, `shell`, `verified`, `started`, followed by `readback <mask>` and the final marker. It verifies the staged probe digest and only emits the actual running configuration into a private `running-readback.set` file after exact candidate matching.

## Observations and limits

[Trial 1](../../../fixtures/captures/vyos/dhcp-lease/trial-1/trial.json) passed on the signed VyOS 2026.12.24-0014 rolling image. All 15 commands in the [candidate](candidate.set) matched the [running configuration](../../../fixtures/captures/vyos/dhcp-lease/trial-1/running-readback.set) after accounting for quoting. The fragment references the existing guest port eth0. Rosetta correctly reports its missing declaration in a standalone check. The probe checked that port separately in the guest.

The probe checked both replies against the same client hardware address, transaction, server, pool, subnet mask, router, DNS address and 3600 second duration. It then installed and read back the acknowledged address and default route inside the client namespace. It verified cleanup before reporting success. Both endpoints shared a kernel. This trial leaves renewal, rebinding, exhaustion, relay behavior, DNS resolution, restart persistence and routed traffic open.
