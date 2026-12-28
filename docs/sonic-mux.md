# SONiC Dual-ToR MUX configuration

Rosetta models a narrow CONFIG_DB subset for Dual-ToR link probing and per-port MUX cable endpoints. The model is for offline review. It does not establish a working ToR pair, cable, host NIC, probe path, or failover behavior.

## Modeled CONFIG_DB

`MUX_LINKMGR.LINK_PROBER` accepts IPv4 and IPv6 probe intervals, positive and negative signal counts, packet-loss telemetry update interval, source MAC selection, and well-known destination MAC enablement. The pinned schema gives defaults of 100 ms for IPv4 interval, 1000 ms for IPv6, 1 positive signal, and 3 negative signals. Confirm the effective values on the installed image. The packet-loss field `interval_pck_loss_count_update` preserves the upstream spelling. The `src_mac` field selects `ToRMac` or `VlanMac`.

`MUX_CABLE` accepts one row per canonical front-panel Ethernet port. Each row requires a `server_ipv4` or `server_ipv6` endpoint. Addresses in this subset must be host prefixes, IPv4 `/32` or IPv6 `/128`, and cannot be unspecified, multicast, loopback, link-local, or IPv4 limited broadcast. A host address cannot be repeated in another endpoint row. Rosetta enforces these restrictions on the modeled host endpoints.

Optional cable fields are `cable_type` (`active-active` or `active-standby`), `prober_type` (`software` or `hardware`), `neighbor_mode` (`host-route` in this subset), and `state` (`auto`, `manual`, `active`, `standby`, or `detach`). System-on-chip (`soc_ipv4` and `soc_ipv6`) host endpoints are allowed only on `active-active` rows. The pinned YANG defines the interface as a reference to a physical SONiC `PORT` and defines SoC addresses as optional active-active fields.

All counter and interval values accepted by the projection are positive decimal integers in the range 1 through 4,294,967,295, matching the positive portion of the YANG `uint32` range. Booleans, zero, signs, leading zeroes, and values above `uint32` maximum are rejected. The upstream `uint32` type also allows zero.

### Active-standby CONFIG_DB example

```json
{
  "MUX_LINKMGR": {
    "LINK_PROBER": {
      "interval_v4": "100",
      "interval_v6": "1000",
      "positive_signal_count": "1",
      "negative_signal_count": "3"
    }
  },
  "MUX_CABLE": {
    "Ethernet0": {
      "server_ipv4": "192.0.2.10/32",
      "server_ipv6": "2001:db8:500::10/128",
      "state": "auto",
      "cable_type": "active-standby",
      "prober_type": "software",
      "neighbor_mode": "host-route"
    }
  }
}
```

The SONiC YANG schemas describe database fields. They do not prove that a vendor image includes a compatible link manager, hardware transceiver daemon, cable driver, or ASIC behavior. The [pinned `sonic-mux-linkmgr.yang`](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-linkmgr.yang) defines probe and link-manager settings. The [pinned `sonic-mux-cable.yang`](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-mux-cable.yang) defines per-port cable types, endpoint prefixes, state, and hardware/software prober choice.

## Physical topology and mode

Active-standby design expects two ToRs connected to a dual-ToR MUX cable and a host NIC. The cable forwards traffic from the active ToR to the host. Traffic arriving from the host is presented to both ToRs. The active ToR serves the host, and the standby ToR reaches the host through the peer ToR and tunnel design. The active-standby design source describes expected packet effects during switchover. Do not infer lossless behavior from a config check.

Active-active design has different host requirements. Both ToRs can carry traffic. The server NIC must distribute host-originated streams across both uplinks, honor ToR forwarding controls, avoid unhealthy links, and replicate the specified probe and neighbor traffic. Active-active is not established by setting `cable_type` alone. The NIC, SoC endpoint, gRPC control path, ToR routing, and physical cable or equivalent must all support the design. See the [SONiC active-active Dual-ToR HLD](https://github.com/sonic-net/SONiC/blob/master/doc/dualtor/active_active_hld.md) and the [SONiC active-standby Dual-ToR HLD](https://github.com/sonic-net/SONiC/blob/master/doc/dualtor/dualtor_active_standby_hld.md).

State values need particular care. `auto` enables automatic failover logic. `manual` disables automatic failover. In the active-active HLD, `active` or `standby` requests a one-time transition and then manual operation. `detach` enables failover logic only for the local side. Avoid using these modes as routine state assertions. Check actual cable and peer state separately from the desired CONFIG_DB state.

The projection intentionally omits other schema fields such as timed oscillation, link-manager logging, suspend timer, peer topology, ASIC details, and controller state. It also narrows the schema's `neighbor-mode` options to `host-route`. This keeps examples limited to host endpoint configurations evidenced by the selected cases.

## Qualification

Before considering a target, qualify its exact SONiC distribution, build, platform, ASIC, link-manager and MUX driver support. Confirm that the host addresses belong to the intended server or SoC endpoints, that all endpoint prefixes and VLAN/routing dependencies match the physical topology, and that each peer has reciprocal, consistent configuration. For active-active, qualify the server NIC and gRPC behavior as well as the ToR configuration. For `prober_type=hardware`, require explicit hardware and image support. Verify probe execution independently.

Read back CONFIG_DB and compare it with the intended candidate. Separately inspect operational MUX state, probe health, peer reachability, routes, hardware status and telemetry. Exercise probe loss, physical link loss, peer failure, cable-control failure, recovery, and traffic behavior only in a purpose-built isolated topology with the relevant host and physical devices. Keep `manual`, `active`, `standby`, and `detach` cases isolated and verify return to the intended automatic state.

The [campaign declaration](../lab/sonic/campaign-mux-10.json) lists ten synthetic source cases, including active-standby, active-active, source MAC choices, thresholds, hardware prober, manual state, and per-port endpoint rows. The [archived observations](../fixtures/captures/sonic/campaigns/sonic-mux-10/manifest.json) matched all ten CONFIG_DB projections on VS master.1318746-cbd805516. This tested storage and field types only. No peer, physical cable or probe engine participated. See [how to reproduce the database checks](../lab/sonic/README.md#dual-tor-link-probes).
