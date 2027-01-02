# SONiC distribution and hardware limits

The [SONiC cases](../fixtures/research/sonic.json) identify their sources and assumptions. Check the distribution, build, configuration plane and ASIC before applying any example.

## Switch startup

The [split-mode workflow](sonic-split.md) checks the switch database and a separate file per routing service. In the [restart trial](../lab/sonic/split/startup/README.md), all seven files stayed on disk. Only BGP responded among those services. Check the running settings, services, neighbors and routes separately.

## EIGRP

The [standalone FRR file checker](sonic-frr-eigrp.md) compares intended settings, returned settings, neighbors and optional installed paths. On the tested build, the shell could return success after rejecting a file. The direct process test bypassed switch startup. The separate split-mode trial preserved the EIGRP file, but the EIGRP service did not respond.

In two [rollback tests](../lab/sonic/split/eigrp/README.md#which-link-carried-the-packets), the removed path still carried packets after two minutes. Check the route and traffic as well as the settings and neighbor list. The [parallel path tests](../lab/sonic/split/eigrp/README.md#does-the-order-of-changes-matter) show why the order of changes matters, even when all pings succeed.

## IS-IS backup paths

Two [three-router trials](../lab/sonic/split/lfa/) exercised level 2 local repair. Both routers calculated a backup, stopped offering it when the port was excluded, and used the longer path after the direct link failed with the backup restored. One IPv6 reply was lost in the first trial. The separate split-mode trial preserved the IS-IS file, but its service did not respond. Check service startup on the target release, hardware forwarding and repair timing.

## IPv6 routing

[Dell Enterprise SONiC OSPFv3](sonic-dell-ospfv3.md) has its own CLI. The community VS trial used the translated FRR configuration. Neither proves that upstream CONFIG_DB can store and activate these settings.

## MAC ACLs

[Netberg’s guide](https://netbergtw.com/top-support/netberg-sonic/access-control-lists-acls/) lists source and destination MAC qualifiers on L3 and L3V6 ACL tables for Aurora 721 running `sonic-broadcom-202311.n0`. Two synthetic cases combine them with IP type selection on an ingress port. Verify rule installation, direction, priority and hardware counters with matching and nonmatching packets. These examples cover MAC qualifiers on IP traffic. Non-IP Ethernet frames require separate tests.

The [upstream ACL design](https://github.com/sonic-net/SONiC/blob/master/doc/acl/acl.md) describes an L3 subset. The [pinned community path index](../inventory/schema/sonic.json) leaves both `ACL_TABLE` and `ACL_RULE` unverified. The [tests](../tests/opennv/test_sonic_coverage.py) keep that limitation visible. No local device evidence is attached to the Netberg cases.

## Application hosting

The [service policy examples](sonic-feature.md) cover CONFIG_DB startup settings on the community VS image. Installation, ownership handoff, instance scope and resource isolation need an installed application and its dependencies.

## Policy-based routing

[Ingress ACL redirects](sonic-redirect.md) now include native CONFIG_DB examples for IPv4 and IPv6. The virtual switch returned the specified fields for twelve next-hop cases and two direct port redirects. The separate [FRR traffic trial](frr-split.md) exercised a different forwarding path. [Two native switch trials](../lab/sonic/acl_redirect/README.md) checked installation, neighbor changes and removal. Hardware behavior, restart and packet delivery remain open.

## IPv6 filters on host ports

[Static router advertisement and DHCPv6 filters](../lab/sonic/first_hop/README.md) were installed on the community virtual switch. Hardware enforcement and protocol-aware protection remain unverified. [AsterNOS Routing and Gateway RA Guard](sonic-asternos-raguard.md) uses separate distribution commands.

## Other unverified configuration paths

| Area | Evidence and open question |
| --- | --- |
| Power over Ethernet | [Dell Enterprise CLI examples](sonic-dell-poe.md) need an eligible power-sourcing port, a powered device and budget measurements. |
| Source guard and QinQ | [AsterNOS Enterprise v6 examples](sonic-distribution.md#asternos-product-lines) use vendor commands. Community table ownership and physical enforcement remain open. |
| DHCP snooping | [Micas and Dell distribution examples](sonic-distribution.md#dhcp-snooping-on-micas-and-dell) have separate model checks. A supported community table and its binding lifecycle remain unverified. |
| IGMP snooping | The [upstream issue](https://github.com/sonic-net/SONiC/issues/2528) discusses the feature. The pinned community index has no snooping table. Verify the actual release and its configuration interface. |
| PTP and SyncE | The [PTP design](https://github.com/sonic-net/SONiC/blob/master/doc/ptp/ptp.md) describes LinuxPTP, hardware clocks, driver and timestamp requirements. Confirm the hardware clock, trapping and device-specific persistence. The index has no PTP or SyncE table. |
