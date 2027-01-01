# SONiC prefix sets

`sonic-prefix-sets` models the pinned `PREFIX_SET` and `PREFIX` CONFIG_DB
tables. Set mode is `IPv4` or `IPv6`; an omitted mode remains omitted and
retains the YANG default of `IPv4`. Prefix members are represented as either
`sequenced-prefix` or `unsequenced-prefix`, matching the two YANG lists beneath
`PREFIX`. Both native forms share one CONFIG_DB table: a sequenced key is
`name|sequence_number|ip_prefix|masklength_range`, while a no-sequence key is
`name|ip_prefix|masklength_range`.

`masklength_range` is part of each native list key, so the model requires it.
It accepts `exact` or a closed `low..high` interval contained within the
network's address width and no shorter than the base prefix. Sequenced entries
require unique uint32 sequence numbers within each set. Native YANG does not
require an action leaf, so an omitted `action` remains absent; when present it
must be `permit` or `deny`. Prefix families must match the effective set mode.

The candidate reference path for BGP bindings is
`sonic-prefix-sets.prefix-set[].name`. BGP inbound/outbound binding checks are
owned by the BGP/reference projection and can resolve only names present in the
combined candidate. For paired route maps, [check individual routes offline](openconfig-bgp-filters.md#check-specific-routes-before-a-migration) or review [what the virtual router accepted and advertised](../lab/sonic/bgp_filters/README.md).

The schema source is the pinned SONiC
[`sonic-routing-policy-sets.yang`](https://github.com/sonic-net/sonic-buildimage/blob/07b0b1a0c25ee58a97959932c46ac11afcce4982/src/sonic-yang-models/yang-models/sonic-routing-policy-sets.yang).
The local generated `sonic-paths.json` index lists `PREFIX_SET` and `PREFIX`
and does not expose a separate `PREFIX_NOSEQ` table, consistent with modeling
both list forms in `PREFIX`.
