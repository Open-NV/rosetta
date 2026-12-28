# Managed L2VPN P2P pair

These synthetic IOS XE Catalyst SD-WAN examples model one single-homed tagged point-to-point service. The endpoint sites are 501 and 602. The local bridge-domain IDs and interface names intentionally differ. Instance ID 217, VC ID 119, Ethernet service-instance ID 31, and the dot1q VLAN 217 agree at both ends. Each remote-site value points to the opposite site.

Cisco's [Release 17.x Layer 2 VPN guide](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/17-x/systems-interfaces/systems-interfaces-guide-17-x/layer2-vpn.html) says the L2VPN instance ID and VC ID must match across the P2P endpoints and, without a service-instance rewrite, the dot1q VLAN must match at all sites. The [qualified command reference](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-l2vpn-sdwan-commands.html) documents the service-instance ID and remote-site operands.

The pair check compares explicit configuration intent only. It does not verify Manager deployment, site identity in a controller, peer state, multihoming, or forwarding.

From the repository root, use the two site IDs in the independent service plan.

```sh
rosetta check-sdwan-pair docs/examples/sdwan-pair/left.cfg docs/examples/sdwan-pair/right.cfg --left-site 501 --right-site 602
```

When a local site ID is present under `system`, it must match the supplied
site. An explicitly disabled service port fails the check. For this symmetric
design, both sides must specify the same set of peered control protocols.
An asymmetric design requires separate review. Exit code 0 means the selected
offline pair checks passed. Exit code 1 indicates an incompatible or incomplete
configuration and exit code 2 indicates an unreadable input or usage error.
