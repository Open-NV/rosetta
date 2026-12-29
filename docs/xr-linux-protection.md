# IOS XR application hosting Linux traffic protection

This projection models the documented `show run linux networking` hierarchy for IOS XR application hosting. It supports the default VRF and IPv4. Each TCP or UDP local port from 1 through 65535 has a deny default action and one or more permitted `HundredGigE` interfaces. A configuration can include multiple protocol and port entries and multiple permitted interfaces per entry.

The intent is to express traffic protection for Linux applications hosted on IOS XR. It does not model general IOS XR packet filtering, interface ACLs, remote or local address matches, IPv6, alternate VRFs, permit defaults, or the special `all` port value. Unsupported syntax fails closed.

Cisco notes that traffic for a protocol and port without a configured protection rule is allowed by default. Cisco also advises against combining native Linux firewall rules with IOS XR Linux traffic protection. `device_check` requires review of this application hosting protection. The model does not establish whether a target device supports or activates the configuration.

See the [IOS XR application hosting examples](../fixtures/research/iosxr.json) and [Cisco IOS XR Application Hosting Configuration Guide, “Configure Traffic Protection for Linux Networking”](https://www.cisco.com/c/en/us/td/docs/iosxr/asr9000/app-hosting/b-application-hosting-configuration-guide-asr9000/access-the-networking-stack.html).
