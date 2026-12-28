# Active probes

`opennv_rosetta.active_probes` provides a profile-scoped projection for persistent probe configuration. It models a small set of ICMP echo and UDP jitter operations for IOS and autonomous IOS XE, an unscheduled ICMP echo operation for qualified IOS XE SD-WAN, ICMP echo and DNS operations for NX-OS, ICMP echo for IOS XR, optional IOS/NX-OS scheduling, and IOS/IOS XE IP SLA reachability tracking. It also models EOS entry into TWAMP Light configuration and VyOS Blackbox Exporter ICMP module settings as separate native forms.

Scheduling an operation with `start-time now` can generate recurring probe traffic when applied. A stored candidate or successful parse is not evidence that a probe ran or reached its target. The projection does not include responders, reactions, traps, path echo, thresholds beyond the represented numeric field, arbitrary IP SLA operation types, interface tracking, or live operational commands.

Numeric IOS/IOS XE interface tracking remains with the FHRP projection. EOS named interface tracking remains with `eos_tracking.py`. The EOS fixture’s `twamp` / `twamp-light` lines only enter the TWAMP Light configuration context; they do not configure reflector defaults, activate a sender profile, or prove reflector operation. VyOS Blackbox Exporter is collector-driven and is not device-originated IP SLA traffic.

Operation IDs, target addresses, supported operation types, timer values, and source-interface names are validated. Track rows retain their referenced operation ID; whether the referenced probe is present in the same candidate remains a device/reference review. No command is executed by this module.

## Sources

- IOS XE IP SLA ICMP Echo command flow and scheduling behavior: [Cisco IP Addressing Configuration Guide, IP SLA ICMP Echo](https://www.cisco.com/c/en/us/td/docs/routers/ios-xe/ip-addressing/ip-addressing/m_sla_icmp_echo.html).
- Qualified IOS XE SD-WAN CLI scope for an unscheduled IP SLA candidate: [Cisco SD-WAN Qualified CLI, Policy Commands](https://www.cisco.com/c/en/us/td/docs/routers/sdwan/command/iosxe/qualified-cli-command-reference-guide/m-policy-commands.html).
- NX-OS IP SLA operation and sender feature, with the requirement to schedule an operation to begin measurement: [Cisco Nexus 9000 IP SLA ICMP Echo](https://www.cisco.com/c/en/us/td/docs/dcn/nx-os/nexus9000/106x/configuration/ip-sla/cisco-nexus-9000-series-nx-os-ip-slas-configuration-guide/m-configuring-icmp-echo-operations.html).
- IOS XR `ipsla` operation configuration: [Cisco 8000 IP SLA configuration, IOS XR 7.11](https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-monitoring/711x/configuration/guide/b-system-monitoring-cg-cisco8k-711x/implementing-ip-service-level-agreements.html).
- Arista TWAMP Light supports active sender and reflector modes; this projection only captures the fixture’s mode entry: [EOS IS-IS and TWAMP Light](https://www.arista.com/en/um-eos/eos-is-is).
- VyOS blackbox exporter exposes an ICMP module for Prometheus blackbox monitoring, a separate service configuration model: [VyOS monitoring](https://docs.vyos.io/en/rolling/configuration/service/monitoring.html).

Release support, source interface existence, target reachability, packet rate, platform scale, and hardware-specific limitations need separate review before applying scheduled probes.
