# VyOS DHCPv4 relay on two isolated Ethernet segments

This experiment uses the same [six commands](candidate.set) as the [configuration-only trial](../relayedge/README.md). It puts a DHCP client and a synthetic DHCP server on opposite sides of the VyOS relay. The two endpoints use separate namespaces inside the guest. There is one network OS, no host interface, no default uplink and no external DHCP server.

| Endpoint | Ethernet link | Function |
| --- | --- | --- |
| Client namespace | eth3 to eth1 | A broadcast client starts without an address and checks the offer and acknowledgement for 192.0.2.100. |
| VyOS relay | eth1 and eth0 | Listen on 192.0.2.1/24, send upstream through 198.51.100.1/24 to 198.51.100.2. |
| Server namespace | eth2 to eth0 | Check the forwarded DISCOVER and REQUEST, then send the OFFER and ACK to the relay address. Return traffic uses 198.51.100.1. |

## What counts as a pass

1. The launcher verifies the [rolling image](https://github.com/vyos/vyos-nightly-build/releases/tag/2026.12.24-0014-rolling) with Minisign and the pinned SHA-256 checksum. The root shell checks the probe digest before running the RAM copy.
2. The probe checks guest identity, interfaces and routing isolation. It commits the fixed candidate, compares the running commands to the baseline and requires all six statements exactly once. Empty eth0 and eth1 parent rows may disappear when they acquire address children. The exported readback reconstructs observed quoting in candidate order. No unfiltered configuration, console, payload, image or account data is exported.
3. The server checks the relay hop, source port, client MAC, transaction ID, relay address and requested address and server selection. The client checks both replies, including the address, server ID, subnet mask and 3,600-second lease. The packet identities are deterministic lab values.
4. Success requires both workers, namespace cleanup, the ordered fixed serial markers and a clean probe exit. The archive retains each attempt independently, with the launcher revision, nine file hashes, timestamps and the digest of the original machine report.

The [VyOS relay guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html) describes listener and upstream roles and the handling of existing relay-agent information. [RFC 2131](https://www.rfc-editor.org/rfc/rfc2131.html) describes the client exchange and the server's return to a nonzero relay address. A normal four-message exchange does not exercise the configured Option 82 discard branch. The [separate policy test](../relayguard/README.md) compares requests carrying an existing Circuit ID. This experiment also leaves address installation, renewal, rebinding, DHCPv6 forwarding, multi-server failover and physical throughput unverified.

## Run and review

With all other network OS guests stopped, run `sh lab/vyos/run.sh relayprobe` from the repository root. Supply the live ISO password at the hidden prompt. Expect one isolated Docker container limited to one CPU and 3 GiB and one 2 GiB single-vCPU TCG guest. Review the bounded output in `.lab-cache/vyos-relayprobe/`. A failed or incomplete attempt carries no success credit. Keep each fresh run in a separate directory.

## Recorded attempts

- [Trial 1](../../../fixtures/captures/vyos/relayprobe/trial-1/trial.json) verified the probe copy. The recorder missed the startup milestone. No readback or packet result was recorded. The next version emits a hard line boundary at startup and checks separate client and server failures.
- [Trial 2](../../../fixtures/captures/vyos/relayprobe/trial-2/trial.json) on a fresh boot returned all [six commands](../../../fixtures/captures/vyos/relayprobe/trial-2/running-readback.set) and completed DISCOVER, OFFER, REQUEST and ACK across both segments. All eight checks passed, including relay and client identity and namespace cleanup. No other guest ran concurrently.
