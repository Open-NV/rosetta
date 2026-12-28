# EOS DHCPv6 server readback campaign

Launch from the repository root after the verified cEOS image and an exclusive
lab slot are available:

```sh
bash lab/eos/run.sh campaign-dhcpv6
```

This mode uses a fresh, Docker-network-isolated guest and the fixed v2
[DHCPv6 manifest](campaign/dhcpv6-v2.json). It checks two global DNS addresses,
an IPv6 subnet with two DNS addresses, and a one-address global configuration line.
It configures no interface, range, uplink, client, or relay and sends no
traffic. The campaign checks CLI acceptance and running-config retention only;
it does not test lease allocation, RA behavior, or packet delivery.

Arista documents DHCPv6 subnet configuration, IPv6 DNS options, and at most two
DNS servers per subnet in the [EOS DHCP overview](https://www.arista.com/en/um-eos/eos-dhcp-overview).
The same guide notes that client DHCPv6 solicitations depend on Router
Advertisements. No RA is configured in this campaign.

The runner refuses a guest whose initial configuration contains the campaign's
DHCP server or documentation-address collision markers. The report is
allowlisted, records only matching configuration lines, and carries the case
set ID `eos-dhcpv6-server-v2`. Reports are written in the external EOS cache.

## Captured trials

Two fresh cEOS runs were captured and replayed by
[`test_eos_dhcpv6_capture.py`](../../tests/opennv/test_eos_dhcpv6_capture.py).
[Trial 1](../../fixtures/captures/eos/dhcpv6/trial-1.json) used v1. Both
per-subnet `dns server ipv6 ...` commands stopped at an unexpected prompt.
That command form is not accepted by the canonical EOS projection. The
[v1 manifest](campaign/dhcpv6-v1.json) remains as the record of the rejected
experiment.

[Trial 2](../../fixtures/captures/eos/dhcpv6/trial-2.json) used v2 and matched
all three allowlists. The allowlist proves line presence only. It cannot establish removal of prior DNS entries. EOS retained `dns server ipv6 ...` for global settings
and `dns server ...` in IPv6 subnet mode. Each passing fragment parses and
round-trips through the canonical model. The focused replay reported three
passing tests, including a check that the rejected v1 subnet spelling cannot
be parsed as supported EOS configuration. These trials cover config readback
only; lease behavior and DHCPv6 client traffic remain untested.
