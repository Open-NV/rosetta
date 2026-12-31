# Optional local BGP peer check

Run `bash lab/eos/run.sh bgp-openconfig` in a Python environment with Rosetta installed to test [an IOS XE session translated through OpenConfig](../../../docs/openconfig-bgp.md). This uses the same isolated speaker and cleanup as `peer`. It permits only the fixed translation, adds a local route for advertisement and compares the complete BGP section before launching the speaker. The output under `captures/routing/` separates the generated commands from the lab setup. See the [saved results](../../../fixtures/captures/eos/openconfig-bgp/).

Run `bash lab/eos/run.sh peer` with the verified cEOSarm archive, checksum and imported ARM64 image described in [the EOS lab](../README.md). The runner brings up exactly one isolated cEOS instance, completes its routing configuration readback and moves the far end of the internal Ethernet1 veth into network namespace `rosetta-peer`. The host has no routes or network connection to the lab. This uses the same TUN and private networking prerequisites as the routing check.

The helper checks the container ID against its exact name, owner label and Docker network mode. It verifies the temporary peer can bind inside the dedicated namespace, then uses `ip netns exec` or `nsenter` there. The reference process speaks IPv4 unicast BGP only. It listens for EOS and can initiate the same connection if the lab's short wait expires. Only two fixed synthetic endpoints are used.

| Endpoint | IPv4 | ASN | Advertised prefix |
|---|---|---:|---|
| EOS Ethernet1 | 192.0.2.101/30 | 64512 | 198.51.100.0/24 |
| Python test peer on labdata0 | 192.0.2.102/30 | 64513 | 203.0.113.0/24 |

The worker requires an OPEN with the expected router ID and AS followed by KEEPALIVE. It advertises the test prefix and checks EOS's announcement. The driver reads the EOS default VRF with `show ip bgp` in the original namespace. A pass requires EOS to select the peer next hop, retain its local prefix and remove the received prefix following withdrawal. An empty or erroneous query cannot establish withdrawal.

Only filtered route rows and metadata are saved in the external EOS cache under `peer/`. Keep private execution logs outside the repository. The caller removes the owned guest on exit. Run `python -m pytest tests/opennv/test_eos_peer.py` for the offline checks. No forwarding, IPv6, multipath, policy, persistence or failure convergence result follows from this test.
