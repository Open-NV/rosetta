# VyOS bridge firewall MAC matching

`opennv_rosetta.vyos_bridge_filter` models one or more built-in `filter` rule sets at `forward`, `input`, `output`, or
`prerouting`, each with an explicit default action and numbered rules. A rule
must include an exact source or destination MAC match. Optional MAC masks must
be paired with the corresponding address. The model preserves rule and
criterion order.

The syntax follows the [VyOS rolling bridge firewall guide](https://docs.vyos.io/en/rolling/configuration/firewall/bridge.html).
It documents the four base processing points, ascending rule-number order,
`accept` and `drop` actions, default actions, source and destination MAC
criteria, and MAC address masks. The documented mask must accompany the
matching side's MAC address. The projection rejects unmodeled criteria and
actions within a selected rule instead of emitting a partial rule.

## Example

```text
set firewall bridge forward filter default-action drop
set firewall bridge forward filter rule 10 action accept
set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34
set firewall bridge forward filter rule 20 action drop
set firewall bridge forward filter rule 20 destination mac-address 02:00:00:00:56:78
set firewall bridge forward filter rule 20 destination mac-address-mask ff:ff:ff:ff:ff:00
```

The module does not cover named custom rule sets, group references, interface
matches, VLAN or EtherType matches, logging, rule disablement, negated MAC
matches, or additional firewall criteria. It checks candidate structure and
syntax only. It does not prove that a bridge exists, that the filter is
attached to the intended traffic path, or that the platform's active firewall
backend applies the rules. Confirm bridge topology and effective firewall
behavior on the target VyOS release before deployment.
