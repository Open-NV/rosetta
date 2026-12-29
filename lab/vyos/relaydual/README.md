# Dual-stack DHCP relay on VyOS Ethernet

The [fixed trial](candidate.set) extends the [IPv4 case](../relayedge/README.md).
Both ports have IPv4 and IPv6 addresses. The client-facing port is `eth1`.
It selects an assigned IPv6 address explicitly. On `eth0` the relay can use
two IPv4 servers and a single IPv6 destination. Both hop limits are five.
The IPv4 configuration discards packets already carrying relay-agent information.
IPv6 requests the interface ID option.

The [rolling guide](https://docs.vyos.io/en/rolling/configuration/service/dhcp-relay.html)
documents the address child of the listen interface. The
[observed configuration](../../../fixtures/captures/vyos/relaydual/running-readback.set)
has that child without a standalone parent. Parsing either representation
must preserve the listener and its chosen address. The [expected model](expected.json)
and the [capture test](../../../tests/opennv/test_vyos_relayedge_capture.py) check both.

Run `sh lab/vyos/run.sh relaydual` from the repository root with the other
network guests off. The live ISO uses two internal Ethernet hubs, no uplink
and no installed image. The runner verifies the ISO signature and digest
before boot, commits the fixed commands and compares the two configuration
snapshots. All 14 statements matched on the recorded boot. The test does
not exchange DHCP packets or establish reachability, lease allocation, option
processing or server failover.
