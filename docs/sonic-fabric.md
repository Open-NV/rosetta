# SONiC SAG and EVPN global projection

This typed subset covers two upstream CONFIG_DB singleton rows in the pinned community SONiC model. `SAG` has the singleton key `GLOBAL` and a required `gateway_mac`. `EVPN_MH_GLOBAL` has the singleton key `default` and optional global timer fields. The module preserves only these table/key/field combinations; other tables and SONiC rows remain available to other projections.

The pinned SAG YANG model identifies the global gateway MAC as the setting used by VLAN static anycast gateway. The MAC value must be configured consistently across the relevant VTEPs, and the VLAN/SVI feature is separate. This projection does not model VLAN binding, IP addresses, or forwarding.

The pinned EVPN model bounds `startup_delay` to 0–3600 seconds, `mac_holdtime` to 0–86400 seconds, and `neigh_holdtime` to 0–86400 seconds. The upstream model supplies defaults of 300, 1080, and 1080 seconds respectively. Omitted values remain omitted so default behavior is not rewritten as explicit configuration. This subset does not establish EVPN multihoming peers, validate hardware support, or measure convergence.

The sources are pinned at commit `07b0b1a0c25ee58a97959932c46ac11afcce4982`:

- [SONiC static anycast gateway YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-static-anycast-gateway.yang)
- [SONiC EVPN YANG](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-evpn.yang)
