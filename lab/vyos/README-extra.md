# VyOS two-commit regression lab

Run `./lab/vyos/run.sh extra` from an editable installation with development dependencies in `.venv`. The [same ISO verification, resource limits and cleanup rules](README.md) apply. The script validates both tracked candidates, boots one guest and processes two phases in order.

1. [Routing](../../fixtures/captures/vyos/routing/candidate.set) sets 32 statements for management, dual-stack Ethernet and loopbacks, blackhole and reject routes, prefix lists, route maps, OSPFv2 and BGP.
2. [Services](../../fixtures/captures/vyos/services/candidate.set) adds a VLAN interface, VRRP, LLDP, remote logging and unattached IPv4 and IPv6 firewall sets. It runs after the routing commit on the same live ISO.

The lab uses synthetic data. It checks the CLI after each line and reads back the running configuration after each commit. An invalid value, failed set or failed commit ends the run. The second group depends on the first. Its readback includes only the second group's allowlist. A missing, repeated or ambiguous statement fails sanitization. Only allowlisted commands are recorded, in candidate order. The host writes each run to a unique directory under `.lab-cache/vyos-extra/`. Review results before updating the tracked evidence. Successful transcripts are deleted. Any raw logs from a failure remain under the private external cache.

## Observed negative control

On the signed 2026.12.24 rolling live ISO, [the original services candidate](../../fixtures/captures/vyos/services-rejected/candidate.set) used `router-solicitation` for ICMPv6. That spelling belongs to ICMPv4. VyOS rejected line 35 and returned to its configuration prompt. Our first runner missed that error. Its subsequent commit left the named accept rule with only the ICMPv6 protocol condition. The [observed output](../../fixtures/captures/vyos/services-rejected/running-readback.set) contains 35 of 36 statements, arranged in device order. The firewall was never attached to a traffic path.

The new candidate uses `nd-router-solicit` from the [VyOS IPv6 firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/ipv6.html) and [pinned type list](https://github.com/vyos/vyos-1x/blob/879ddc3b32f6bc39e50c897b29afe77f919a80dd/interface-definitions/include/firewall/icmpv6-type-name.xml.i). The CLI runner, offline path validator and typed parser now reject the earlier case. CI compares the missing condition explicitly so a broader accept rule cannot count as a match.

No routing adjacency, election, forwarding, filtering, remote service or reboot behavior is established by this campaign.

## Corrected replay

The fresh run matched the original 32 routing statements again. The [second commit](../../fixtures/captures/vyos/services/running-readback.set) returned all 36 allowlisted statements including the ICMPv6 selector. The [ISO and capture record](../../fixtures/captures/vyos/services/provenance.json) identifies the build and limits. Read both phases in order to reconstruct this attempt. Its first readback was identical to the earlier routing capture, whose original timestamp is preserved.
